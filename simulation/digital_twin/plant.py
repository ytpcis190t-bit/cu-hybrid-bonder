"""디지털 트윈 플랜트 — 인터페이스 규약 7장의 `plant.step(dt_s, act) → sensors` 형태로 묶은 것.

기존 부품 모델(thermal.py · force_axis.py)을 그대로 쓰고, 센서 · 구동부 모델과 고장 주입을 더했다.
센서 · 구동부 값의 근거는 hardware/specs/hw_params.json (규약 7.3 HW 확인 값).

    plant = Plant(seed=0)
    sensors = plant.step(0.001, act)        # act: 펌웨어 출력이 HW 인터록을 거친 뒤의 값 (dict)

좌표 · 단위는 규약 3장: z_mm 는 상한 0, 하강 +. 하중 N, 온도 °C, 압력 Torr.
통신 지연은 여기서 넣지 않는다 (simulation/sil/bus.py 에서 센서 · 명령 양쪽에 넣는다).

작성 고민수 (SIL4) · 통합 최인수 (v0.6): 고민수 플랜트에 시퀀서용 카메라 기구 · 가스 벤트 ·
고장 이름 호환(overtemp, overload_sw)을 더함. 표시: [통합]
"""
import json
import math
import os
from dataclasses import dataclass, field, replace

import numpy as np

from .force_axis import ForceAxis, ForceAxisParams
from .thermal import ChuckThermal, HeadThermal, Thermocouple


def _clamp(x, lo, hi):
    """스칼라 범위 제한 (np.clip 보다 약 20배 빠름 — 1 ms 루프에서 매 틱 여러 번 부름)."""
    return lo if x < lo else hi if x > hi else float(x)

_HERE = os.path.dirname(os.path.abspath(__file__))
_HW = os.path.normpath(os.path.join(_HERE, "..", "..", "hardware", "specs", "hw_params.json"))


def load_hw_params(path=_HW):
    try:
        return json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:          # HW 폴더가 없을 때도 돌아가게 기본값
        return None


FAULTS = ("door_open", "estop", "overload", "overload_sw", "coolant_low", "h2_leak", "cam_in",
          "heater_short", "tc_drift")
FAULT_ALIASES = {"overtemp": "heater_short"}          # [통합] HMI v0.5 이름 호환


@dataclass
class PlantParams:
    z0_mm: float = 5.0                  # 시작 높이: 상한 근처 대기 (접촉 위치 60 mm)
    chuck_t0_c: float = 25.0            # 척 초기 온도 (척은 열용량이 커서 데모에서는 미리 예열해 둠)
    z_res_mm: float = 1e-4              # Z 유효 분해능 0.1 µm (hw_params)
    coolant_nominal_lpm: float = 2.0
    coolant_fault_lpm: float = 0.3
    p_ult_torr: float = 5e-4
    tau_pump_s: float = 9.4
    tau_vent_s: float = 2.0             # [통합] 가스 투입(벤트) 시정수 [가정]
    leak_torr_s: float = 1e-4           # [통합] 펌프 OFF · 가스 OFF 일 때 누설 [가정]
    camera_travel_s: float = 0.5        # [통합] 2시야 카메라 진입 · 후퇴 시간 [가정]
    bimetal_tau_s: float = 6.0          # 바이메탈 서모스탯 열 지연 (safety_sim 과 같은 가정)
    bimetal_open_c: float = 430.0
    bimetal_close_c: float = 400.0
    overload_extra_um: float = 30.0     # 'overload' 고장: 접촉 위치가 30 µm 올라옴 → +60 N (HW 90 N 단까지)
    overload_sw_extra_um: float = 7.0   # [통합] 'overload_sw' 고장: +7 µm → 약 58 N (SW 55 N 단만)
    tc_drift_c: float = 25.0            # 'tc_drift' 고장: TC1 만 25 °C 낮게 읽음 (열전대 열화)
    force: ForceAxisParams = field(default_factory=lambda: replace(ForceAxisParams(), transport_delay_s=0.0))


class Plant:
    def __init__(self, p: PlantParams = PlantParams(), seed=0, dt_s=0.001):
        p = replace(p)
        hw = load_hw_params()
        if hw:
            s = hw["sensors"]
            p = replace(p, z_res_mm=s["z_enc_mm"]["resolution_um"] * 1e-3,
                        coolant_nominal_lpm=s["coolant_lpm"]["nominal_lpm"],
                        p_ult_torr=s["p_chamber_torr"]["p_ult_torr"], tau_pump_s=s["p_chamber_torr"]["tau_s"],
                        force=replace(p.force, loadcell_noise_n=s["loadcell_n"]["noise_sigma_n"]))
        self.p = p
        self.dt_s = dt_s
        self.rng = np.random.default_rng(seed)
        self.head = HeadThermal()
        self.chuck = ChuckThermal(t0_c=p.chuck_t0_c)
        self.axis = ForceAxis(p.force, z0_m=p.z0_mm / 1000, dt_s=dt_s, rng=self.rng)
        self.tc1 = Thermocouple(rng=self.rng)
        self.tc2 = Thermocouple(rng=self.rng)
        self.tcc = Thermocouple(rng=self.rng)
        self.t_s = 0.0
        self.p_torr = 760.0
        self.pump_t_s = None
        self.cam_pos = 0.0                  # [통합] 0 = 후퇴, 1 = 진입
        self.bimetal_c = 25.0
        self.bimetal_open = False
        self.faults = set()
        self.cmd_seq_echo = 0
        self.last = {}

    # ---- 고장 주입 (규약 4.2 INJECT_FAULT + 시험용)
    def inject(self, name, on=True):
        name = FAULT_ALIASES.get(name, name)
        assert name in FAULTS, name
        (self.faults.add if on else self.faults.discard)(name)
        if name in ("overload", "overload_sw"):
            self._apply_contact_shift()

    def inject_fault(self, name):          # [통합] MachineBackend 이름
        self.inject(name, True)

    def clear_faults(self):                # [통합] 주입한 고장을 모두 없앤다
        self.faults.clear()
        self._apply_contact_shift()

    def _apply_contact_shift(self):
        um = 0.0
        if "overload" in self.faults:
            um = self.p.overload_extra_um
        elif "overload_sw" in self.faults:
            um = self.p.overload_sw_extra_um
        self.axis.p = replace(self.axis.p, z_contact_m=self.p.force.z_contact_m - um * 1e-6)

    def step(self, dt_s, act):
        p = self.p
        self.t_s += dt_s
        # 히터: K1 · K2 가 닫혀 있을 때만 전력. MOSFET 단락이면 PWM 과 상관없이 최대 출력
        heat_power = act.get("heater_power", True)
        duty = act.get("heater_duty", 0.0)
        if "heater_short" in self.faults:
            duty = 1.0
        duty = duty if heat_power else 0.0
        if self.bimetal_open:                       # 바이메탈은 히터 전원선에 직렬
            duty = 0.0
        self.head.step(dt_s, duty, n2_on=act.get("coolant_n2_on", False))
        chuck_duty = act.get("chuck_heater_duty", 0.0) if heat_power else 0.0
        self.chuck.step(dt_s, chuck_duty)
        # 바이메탈 서모스탯 (히터 블록 온도를 열 지연으로 따라감)
        self.bimetal_c += dt_s / p.bimetal_tau_s * (self.head.t_heater_c - self.bimetal_c)
        if self.bimetal_c >= p.bimetal_open_c:
            self.bimetal_open = True
        elif self.bimetal_c <= p.bimetal_close_c:
            self.bimetal_open = False
        # Z 축: STO 면 토크가 없고 SBC 브레이크로 멈춤
        v_mm_s = 0.0 if act.get("sto_state", False) else act.get("z_vel_cmd_mm_s", 0.0)
        if act.get("sto_state", False):
            self.axis.v_m_s = 0.0
        self.axis.step(v_mm_s / 1000.0, self.head.t_tool_c)
        # 진공 · 가스 [통합]: 가스가 들어가면 상압으로 벤트, 아니면 펌프 배기 곡선, 둘 다 없으면 누설
        gas = act.get("gas_valve", "OFF")
        if gas != "OFF":
            self.p_torr += (760.0 - self.p_torr) * (1 - math.exp(-dt_s / p.tau_vent_s))
            self.pump_t_s = None
        elif act.get("pump_on", False):
            self.pump_t_s = 0.0 if self.pump_t_s is None else self.pump_t_s + dt_s
            self.p_torr = p.p_ult_torr + (self.p_torr - p.p_ult_torr) * math.exp(-dt_s / p.tau_pump_s)
        else:
            self.p_torr = min(760.0, self.p_torr + p.leak_torr_s * dt_s)
        # 카메라 기구 [통합]
        target = 1.0 if act.get("camera_in", False) else 0.0
        step = dt_s / p.camera_travel_s
        self.cam_pos += _clamp(target - self.cam_pos, -step, step)
        self.cmd_seq_echo = act.get("seq", self.cmd_seq_echo)
        return self.sensors()

    def sensors(self):
        p = self.p
        f = self.faults
        tc1 = self.tc1.read(self.dt_s, self.head.t_tool_c) - (p.tc_drift_c if "tc_drift" in f else 0.0)
        tc2 = self.tc2.read(self.dt_s, self.head.t_tool_c)
        z_mm = round(self.axis.z_m * 1000 / p.z_res_mm) * p.z_res_mm
        s = {
            "t_s": self.t_s,
            "loadcell_n": self.axis.read_loadcell(),
            "tc_tool_c": tc1, "tc_tool2_c": tc2,
            "tc_chuck_c": self.tcc.read(self.dt_s, self.chuck.t_c),
            "z_enc_mm": z_mm,
            "p_chamber_torr": self.p_torr,
            "coolant_lpm": p.coolant_fault_lpm if "coolant_low" in f else p.coolant_nominal_lpm,
            "door1_closed": "door_open" not in f, "door2_closed": True,
            "estop_ok": "estop" not in f,
            "cam_inserted": ("cam_in" in f) or self.cam_pos > 0.99,
            "h2_leak_ok": "h2_leak" not in f,
            "bimetal_open": self.bimetal_open,
            "cmd_seq_echo": self.cmd_seq_echo,
            # 참값 (기록 · 평가용 — 펌웨어는 쓰지 않음)
            "_true": {"t_tool_c": self.head.t_tool_c, "t_heater_c": self.head.t_heater_c, "force_n": self.axis.force_n,
                      "z_mm": self.axis.z_m * 1000, "t_chuck_c": self.chuck.t_c},
        }
        s["door_closed"] = s["door1_closed"] and s["door2_closed"]     # 규약 v0.3 이름 호환
        return s
