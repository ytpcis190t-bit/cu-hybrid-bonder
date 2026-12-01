"""디지털 트윈 플랜트 전체: 구동 출력(Actuators) → 물리 → 센서(Sensors).

규약 7.2 의 호출 모양  sensors = plant.step(dt_s, act)  을 따른다.
SIL 펌웨어(고민수)와 임시 대역(StubBackend)이 모두 이 플랜트를 쓴다.

포함 내용
    헤드 2-노드 열모델, 척 열모델, 열전대 3개, Z축·접촉·로드셀, 챔버 압력·가스, 냉각수,
    카메라 진입 기구, 안전 릴레이(6개 신호 직렬: 비상정지·도어·서모스탯·냉각수·H₂·과하중 스위치 중 5개 모델링),
    데모용 고장 주입
"""
from dataclasses import dataclass, replace

import numpy as np

from software.firmware_sil.signals import Actuators, GasMode, Sensors

from .force_axis import ForceAxis, ForceAxisParams
from .thermal import ChuckThermal, ChuckThermalParams, HeadThermal, Thermocouple

FAULTS = ("door_open", "overtemp", "overload", "coolant_low", "cam_in", "estop", "h2_leak")


@dataclass
class ChamberParams:
    p_atm_torr: float = 760.0
    p_base_torr: float = 1e-4        # 펌프 도달 압력 [가정]
    tau_pump_s: float = 3.0          # 배기 시정수 [가정: 760 → 10⁻³ Torr 약 40 s]
    tau_vent_s: float = 2.0
    leak_torr_s: float = 1e-4
    coolant_nominal_lpm: float = 2.0
    coolant_fault_lpm: float = 0.2
    camera_travel_s: float = 0.5     # 카메라 진입·후퇴 시간 [가정]
    thermostat_open_c: float = 430.0


class Plant:
    def __init__(self, dt_s=0.001, seed=None, z0_mm=0.0, chamber: ChamberParams = ChamberParams(),
                 axis: ForceAxisParams = ForceAxisParams(),
                 chuck: ChuckThermalParams = ChuckThermalParams(c_j_k=150.0)):
        self.dt_s = dt_s
        self.rng = np.random.default_rng(seed)
        self.cp = chamber
        self.head = HeadThermal()
        self.chuck = ChuckThermal(chuck)
        self.axis = ForceAxis(axis, z0_m=z0_mm / 1000, dt_s=dt_s, rng=self.rng)
        self.tc1 = Thermocouple(rng=self.rng)
        self.tc2 = Thermocouple(rng=self.rng)
        self.tc_chuck = Thermocouple(tau_s=1.0, rng=self.rng)
        self.t_s = 0.0
        self.p_torr = chamber.p_atm_torr
        self.cam_pos = 0.0                # 0 = 후퇴, 1 = 진입
        self.relay_ok = True
        self.thermostat_ok = True
        self.faults = set()
        self.sensors = self._read(Actuators())

    # ── 고장 주입 ─────────────────────────────────────────
    def inject_fault(self, name):
        if name not in FAULTS:
            raise ValueError(f"알 수 없는 고장 {name}, 가능: {FAULTS}")
        self.faults.add(name)
        if name == "overload":
            self.axis.z_m += 30e-6        # 순간적인 Z 튐 (+30 µm → 약 +60 N)

    def clear_faults(self):
        self.faults.clear()

    def reset_safety(self):
        """안전 릴레이 재투입: 입력이 모두 정상일 때만."""
        if all(self._relay_inputs().values()):
            self.relay_ok = True
        return self.relay_ok

    def _relay_inputs(self):
        return {
            "IL_ESTOP": "estop" not in self.faults,
            "IL_DOOR": "door_open" not in self.faults,
            "IL_OVERTEMP": self.thermostat_ok,
            "IL_COOLANT": "coolant_low" not in self.faults,
            "IL_H2_LEAK": "h2_leak" not in self.faults,
        }

    def hw_trips(self):
        return tuple(k for k, ok in self._relay_inputs().items() if not ok)

    # ── 물리 진행 ─────────────────────────────────────────
    def step(self, dt_s, act: Actuators) -> Sensors:
        cp = self.cp
        # 안전 릴레이: 입력이 하나라도 끊기면 떨어지고, reset_safety() 전까지 유지
        if self.head.t_heater_c >= cp.thermostat_open_c:
            self.thermostat_ok = False
        elif self.head.t_heater_c < cp.thermostat_open_c - 30:
            self.thermostat_ok = True          # 서모스탯은 식으면 자동 복귀 (릴레이는 래치)
        if not all(self._relay_inputs().values()):
            self.relay_ok = False

        duty = 1.0 if "overtemp" in self.faults else act.heater_duty   # SSR 단락 고장
        if not self.relay_ok:
            duty = 0.0                         # 릴레이가 히터 전원을 물리적으로 끊음
        chuck_duty = act.chuck_heater_duty if self.relay_ok else 0.0
        self.head.step(dt_s, duty, n2_on=act.coolant_n2_on)
        self.chuck.step(dt_s, chuck_duty)

        v_cmd = 0.0 if (act.sto_active or not self.relay_ok) else act.z_vel_cmd_mm_s / 1000
        self.axis.step(v_cmd, self.head.t_tool_c)

        gas = GasMode.OFF if "h2_leak" in self.faults else act.gas_mode
        if gas != GasMode.OFF:
            self.p_torr += (cp.p_atm_torr - self.p_torr) * (1 - np.exp(-dt_s / cp.tau_vent_s))
        elif act.pump_on:
            self.p_torr = cp.p_base_torr + (self.p_torr - cp.p_base_torr) * np.exp(-dt_s / cp.tau_pump_s)
        else:
            self.p_torr = min(cp.p_atm_torr, self.p_torr + cp.leak_torr_s * dt_s)

        target = 1.0 if act.camera_in else 0.0
        self.cam_pos += float(np.clip(target - self.cam_pos, -dt_s / cp.camera_travel_s,
                                      dt_s / cp.camera_travel_s))
        self.t_s += dt_s
        self.sensors = self._read(act)
        return self.sensors

    def _read(self, act):
        dt = self.dt_s
        cp = self.cp
        return Sensors(
            t_s=self.t_s,
            loadcell_n=self.axis.read_loadcell(),
            tc_tool_c=self.tc1.read(dt, self.head.t_tool_c),
            tc_tool2_c=self.tc2.read(dt, self.head.t_tool_c),
            tc_chuck_c=self.tc_chuck.read(dt, self.chuck.t_c),
            z_enc_mm=self.axis.z_m * 1000,
            p_chamber_torr=self.p_torr,
            coolant_lpm=cp.coolant_fault_lpm if "coolant_low" in self.faults else cp.coolant_nominal_lpm,
            door_closed="door_open" not in self.faults,
            estop_ok="estop" not in self.faults,
            cam_inserted=("cam_in" in self.faults) or self.cam_pos > 0.99,
            h2_leak_ok="h2_leak" not in self.faults,
            thermostat_ok=self.thermostat_ok,
            safety_relay_ok=self.relay_ok,
        )
