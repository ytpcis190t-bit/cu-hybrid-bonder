"""SilBackend — 시퀀서·HMI 가 쓰는 장비 (작업 14번, 규약 7.4).

고민수 SIL4 구성(펌웨어 · 통신 지연 · HW 인터록 · 플랜트)을 MachineBackend 모양으로 감싼다.
simulation/sil/runner.py 의 SilLoop 와 같은 순서로 1 ms 틱을 돈다:

    센서(지연) → Firmware.tick() → 명령(지연) → HwInterlock.tick() (배선, 지연 없음) → Plant.step()

시퀀서가 받는 센서도 펌웨어와 같은 지연된 센서다 (실제로 PC 는 제어기를 거쳐 센서를 읽는다).
"""
import os
import sys

from simulation.digital_twin.plant import Plant, PlantParams
from simulation.sil.bus import Bus

from .firmware import Firmware, FirmwareConfig
from .signals import FirmwareStatus, MachineBackend, Mode, Sensors, Setpoint

_HW_SIM = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                        "..", "..", "hardware", "wiring", "sim"))
if _HW_SIM not in sys.path:
    sys.path.insert(0, _HW_SIM)
import hw_interlock  # noqa: E402  (고민수 HW 안전 회로 모델, WIR_02)

HW_IDS = tuple(hw_interlock.ALARM)          # IL_ESTOP, IL_DOOR, IL_OVERTEMP, IL_COOLANT, IL_OVERLOAD, IL_H2_LEAK
_SENSOR_KEYS = [f for f in Sensors.__dataclass_fields__ if f not in
                ("sr_stop_ok", "sr_heat_ok", "k_feedback_ok", "sto_state")]


class SilBackend(MachineBackend):
    def __init__(self, seed=0, delay_s=0.005, fw_cfg: FirmwareConfig = None,
                 plant_params: PlantParams = None, dt_s=0.001):
        self.dt_s = dt_s
        self.delay_s = delay_s
        self.plant = Plant(plant_params or PlantParams(), seed=seed, dt_s=dt_s)
        self.bus = Bus(delay_s, dt_s)
        self.fw = Firmware(fw_cfg or FirmwareConfig())
        self.hw = hw_interlock.HwInterlock()
        self._raw = self.plant.sensors()
        self._hw_status = {"sr_stop_ok": False, "sr_heat_ok": False, "k_feedback_ok": True,
                           "sto_state": True, "heater_power": False, "gas_power": False,
                           "interlocks": {k: "OK" for k in HW_IDS}, "msg": {}}
        self._reset_ticks = 0
        self.reset_safety()                    # 전원 투입 후 운전자 리셋 (SilLoop 의 reset_at=0.01 과 같음)
        self.sensors = self._to_sensors(self._raw)
        self.status = FirmwareStatus()

    # ── MachineBackend ───────────────────────────────────
    def inject_fault(self, name):
        self.plant.inject(name)

    def clear_faults(self):
        self.plant.clear_faults()

    def reset_safety(self):
        """펌웨어 감시 래치 해제 → (통신 지연이 지난 뒤) 안전 릴레이 리셋 펄스.

        펌웨어가 SW 정지 요청을 내린 상태였다면, 해제된 명령이 버스 지연을 지나 HW 에 도착한 뒤에
        리셋해야 SR1 입력이 닫혀 있어 릴레이가 붙는다 (교차 확인 15번에서 찾은 문제).
        """
        self.fw.reset()
        self._reset_ticks = self.bus.n_cmd + self.bus.n_sensor + 2

    def step(self, dt_s, sp: Setpoint):
        s_fw = self.bus.sensors({**self._raw, **self._hw_status})
        d = sp.to_dict()
        if not d.pop("heater_enable"):          # 시퀀서가 히터를 끄라고 한 모드: 펌웨어는 TEMP 루프 안 돌림
            if d["mode"] in ("TEMP_ONLY",):
                d["mode"] = "IDLE"
        act = self.fw.tick(s_fw, d)
        if d["mode"] in ("POSITION", "FORCE_CTRL") and sp.t_set_c is None:
            act = {**act, "heater_duty": 0.0}
        if sp.t_chuck_set_c is None:
            act = {**act, "chuck_heater_duty": 0.0}
        act_d = self.bus.command(act)
        reset = self._reset_ticks == 1          # 마지막 틱에 리셋 신호 (하강 에지 감지용으로 한 틱 전은 해제 상태)
        if self._reset_ticks:
            self._reset_ticks -= 1
        gated, st = self.hw.tick(self._raw, act_d, reset=reset,
                                 sw_stop_request=act_d.get("sw_stop_request", False), dt=dt_s)
        self._hw_status = st
        gated.update(heater_power=st["heater_power"], sto_state=st["sto_state"], seq=act_d["seq"])
        self._raw = self.plant.step(dt_s, gated)
        self.sensors = self._to_sensors({**s_fw, **{k: st[k] for k in
                                                    ("sr_stop_ok", "sr_heat_ok", "k_feedback_ok", "sto_state")}})
        self.status = self._status(st)
        return self.sensors, self.status

    # ── 변환 ─────────────────────────────────────────────
    def _to_sensors(self, d):
        kw = {k: d[k] for k in _SENSOR_KEYS if k in d}
        for k in ("sr_stop_ok", "sr_heat_ok", "k_feedback_ok", "sto_state"):
            kw[k] = d.get(k, self._hw_status.get(k, True))
        return Sensors(**kw)

    def hw_inputs_open(self):
        """지금 열려 있는 HW 인터록 입력 (래치와 별개 — 원인이 남아 있는지). 10 ms 마다 갱신."""
        self._open_k = getattr(self, "_open_k", 0) + 1
        if self._open_k >= 10 or not hasattr(self, "_open_cache"):
            self._open_k = 0
            t_save, since = self.hw.t, self.hw._tc2_over_since     # contacts() 는 TC2 판정 타이머를 건드림
            ch = self.hw.contacts(self._raw)
            self.hw.t, self.hw._tc2_over_since = t_save, since
            self._open_cache = tuple(k for k in HW_IDS if not all(ch[k]))
        return self._open_cache

    def _status(self, st):
        fws = self.fw.status()
        return FirmwareStatus(
            mode=Mode(fws["mode"]) if fws["mode"] in Mode.__members__ else Mode.IDLE,
            hw_heater_cut=not st["heater_power"], sto_active=bool(st["sto_state"]),
            gas_power=bool(st["gas_power"]),
            hw_trips=self.hw_inputs_open(),
            hw_latched=tuple(k for k, v in st["interlocks"].items() if v == "TRIP"),
            fw_trips=tuple(fws["trips"]), fw_alarms=tuple(fws["alarms"]),
            rtt_ms=fws["rtt_ms"], relay_msg=" / ".join(v for v in st.get("msg", {}).values() if v))
