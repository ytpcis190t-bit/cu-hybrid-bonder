"""SIL 실행기: 1 ms 기본 틱으로 플랜트 · 버스 · 펌웨어 · HW 인터록을 함께 돌린다.

    tick k:  센서(지연) → firmware.tick() → 명령(지연) → HW 인터록(배선이라 지연 없음) → plant.step()
"""
import os
import sys
from dataclasses import dataclass

import numpy as np

from simulation.digital_twin.plant import Plant, PlantParams
from software.firmware_sil import Firmware, FirmwareConfig

from .bus import Bus

_HW_SIM = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hardware", "wiring", "sim"))
if _HW_SIM not in sys.path:
    sys.path.insert(0, _HW_SIM)
import hw_interlock  # noqa: E402  (고민수 HW 안전 회로 모델, 규약 8장)

DT = 0.001
LOG_KEYS = ("t", "t_tool", "t_heater", "t_chuck", "tc1", "force", "f_meas", "z", "v_cmd", "duty", "heat_power",
            "sto", "gas_power", "rtt_ms", "mode")


@dataclass
class SilResult:
    log: dict
    alarms: dict          # 코드 → 처음 시각
    hw_trips: dict        # IL → 처음 시각
    fw_trips: list
    events: list

    def at(self, key, t0, t1=None):
        t = self.log["t"]
        m = (t >= t0) if t1 is None else (t >= t0) & (t < t1)
        return self.log[key][m]


class SilLoop:
    def __init__(self, delay_s=0.005, seed=0, fw_cfg: FirmwareConfig = None, plant_params: PlantParams = None,
                 hw_overrides=None):
        self.plant = Plant(plant_params or PlantParams(), seed=seed, dt_s=DT)
        self.bus = Bus(delay_s, DT)
        self.fw = Firmware(fw_cfg or FirmwareConfig())
        self.hw = hw_interlock.HwInterlock()
        self.hw_saved = {}
        for k, v in (hw_overrides or {}).items():            # 예: {"IL_OVERTEMP.hw_trip_c": 1e9} 로 TC2 한계 제어기 빼기
            il, fld = k.split(".")
            self.hw_saved[(il, fld)] = hw_interlock.IL[il][fld]
            hw_interlock.IL[il][fld] = v
        self.sensors = self.plant.sensors()
        self.hw_status = {"sr_stop_ok": False, "sr_heat_ok": False, "k_feedback_ok": True, "sto_state": True}
        self.alarms, self.hw_first, self.events = {}, {}, []

    def close(self):
        for (il, fld), v in self.hw_saved.items():
            hw_interlock.IL[il][fld] = v

    def run(self, schedule, duration_s, faults=(), reset_at=(0.01,), log_every=10):
        """schedule(t) → setpoint dict. faults: [(t_on, name, kwargs)] — kwargs 는 Plant 파라미터 덮어쓰기."""
        n = int(round(duration_s / DT))
        logs = {k: [] for k in LOG_KEYS}
        faults = sorted(faults, key=lambda f: f[0])
        fi = 0
        try:
            for k in range(n):
                t = k * DT
                while fi < len(faults) and t >= faults[fi][0]:
                    _, name, kw = faults[fi]
                    for a, b in (kw or {}).items():
                        setattr(self.plant.p, a, b)
                    self.plant.inject(name)
                    self.events.append((t, f"고장 주입: {name}"))
                    fi += 1
                sp = schedule(t)
                s_fw = self.bus.sensors({**self.sensors, **self.hw_status})
                if sp.get("fw_reset"):
                    self.fw.reset()
                act = self.fw.tick(s_fw, sp)
                act_d = self.bus.command(act)
                reset = any(abs(t - r) < DT / 2 for r in reset_at) or sp.get("hw_reset", False)
                gated, st = self.hw.tick(self.sensors, act_d, reset=reset, sw_stop_request=act_d.get("sw_stop_request", False), dt=DT)
                self.hw_status = {k2: st[k2] for k2 in ("sr_stop_ok", "sr_heat_ok", "k_feedback_ok", "sto_state")}
                for il, v in st["interlocks"].items():
                    if v == "TRIP" and il not in self.hw_first:
                        self.hw_first[il] = t
                for code in st["alarms"]:
                    self.alarms.setdefault(code, t)
                gated.update(heater_power=st["heater_power"], sto_state=st["sto_state"], seq=act_d["seq"])
                self.sensors = self.plant.step(DT, gated)
                if k % log_every == 0:
                    tr = self.sensors["_true"]
                    for key, val in (("t", t), ("t_tool", tr["t_tool_c"]), ("t_heater", tr["t_heater_c"]), ("t_chuck", tr["t_chuck_c"]),
                                     ("tc1", self.sensors["tc_tool_c"]), ("force", tr["force_n"]), ("f_meas", self.sensors["loadcell_n"]),
                                     ("z", tr["z_mm"]), ("v_cmd", act["z_vel_cmd_mm_s"]), ("duty", act["heater_duty"]),
                                     ("heat_power", st["heater_power"]), ("sto", st["sto_state"]), ("gas_power", st["gas_power"]), ("rtt_ms", self.fw.rtt_s * 1e3),
                                     ("mode", self.fw.mode)):
                        logs[key].append(val)
        finally:
            self.close()
        for code, t0 in self.fw.alarms.items():
            self.alarms.setdefault(code, t0)
        log = {k: np.array(v) for k, v in logs.items()}
        res = SilResult(log, dict(sorted(self.alarms.items())), dict(self.hw_first), sorted(self.fw.trips), self.events)
        res.loop_calls = dict(self.fw.loop_calls)
        return res
