"""SIL 펌웨어 — 고정 주기 제어 루프를 플랜트와 독립된 모듈로 (작업 13번).

규약 7.2: 기본 틱 1 ms 마다 `actuators = firmware.tick(sensors, setpoint)` 를 한 번 부른다.
    하중 루프   1 ms  I-P (software.control.loops.ForceLoop)          → Z 속도 명령
    온도 루프  10 ms  모델 FF + PID (software.control.loops.TemperatureLoop) → 툴 히터 duty
    척 온도    10 ms  PID                                               → 척 히터 duty
    위치 모드   1 ms  P + 속도 제한 (접근 · 후퇴)

펌웨어 감시 (1 ms, 시퀀서보다 빠른 1차 보호 — 알람 처리는 시퀀서 몫, 여기서는 출력을 안전하게 하고 코드만 올린다)
    IL_OVERTEMP (SW)  TC1 > 410 °C 또는 |TC1 − TC2| > 15 °C → 히터 0, SAFE                 A003
    IL_OVERLOAD (SW)  하중 > 55 N → Z 정지 후 0.5 mm 후퇴                                    A005
    IL_CAM_HEAD       카메라 삽입 중 하강량 > 15 mm 에서 하강 명령 → 하강 금지                A008
    히터 감시         명령 0 인데 툴이 0.5 s 이상 +30 K 상승 → SW 정지 요청(SR1)           A010
    통신 지연 감시     명령 왕복 지연 > 8 ms 경고, > 11 ms 하중 제어 정지 · 후퇴             A901 · A902
HW 안전 회로 상태(sr_stop_ok · sr_heat_ok)를 읽어, 차단된 출력의 적분기를 멈춘다 (재기동 시 튐 방지).
"""
from dataclasses import dataclass, field

import numpy as np

from software.control.controllers import PID, Limits
from software.control.loops import ForceLoop, ForceLoopConfig, TemperatureLoop, TempLoopConfig


def _clamp(x, lo, hi):
    """스칼라 범위 제한 (np.clip 보다 약 20배 빠름 — 1 ms 루프에서 매 틱 여러 번 부름)."""
    return lo if x < lo else hi if x > hi else float(x)

MODES = ("IDLE", "TEMP_ONLY", "FORCE_CTRL", "POSITION", "SAFE")


@dataclass
class GuardConfig:
    overtemp_c: float = 410.0
    tc_diff_c: float = 15.0
    overload_n: float = 55.0
    retreat_mm: float = 0.5
    cam_safe_mm: float = 15.0
    heater_watch_k: float = 30.0
    heater_watch_s: float = 0.5
    delay_warn_s: float = 0.008
    delay_stop_s: float = 0.011
    enabled: bool = True


@dataclass
class FirmwareConfig:
    base_dt_s: float = 0.001
    force: ForceLoopConfig = field(default_factory=ForceLoopConfig)
    temp: TempLoopConfig = field(default_factory=TempLoopConfig)
    chuck_kp: float = 0.08          # duty/K  [가정: 척 1-노드 모델 400 J/K, 600 W 에 맞춤]
    chuck_ki: float = 0.004
    pos_kp: float = 8.0             # (mm/s)/mm
    pos_vmax_mm_s: float = 20.0     # 위치 모드 최대 속도 (서보 한계 20 mm/s)
    approach_vmax_mm_s: float = 0.5 # 접촉 근처 탐색 속도
    contact_n: float = 0.3          # 이 하중을 넘으면 접촉으로 봄 (POSITION → 하중 제어 인계).
                                    # [수정 최인수] 1.0 → 0.3 N: 시퀀서 접촉 감지(0.3 N)와 맞춤. 1.0 이면 0.3–1.0 N 사이에
                                    # 0.5 mm/s 로 더 내려가 5 N 가접합이 6.5 N 까지 튐 (접촉 강성 2 MN/m)
    guard: GuardConfig = field(default_factory=GuardConfig)


class Firmware:
    def __init__(self, cfg: FirmwareConfig = FirmwareConfig()):
        self.cfg = cfg
        self.k = 0
        self.force = ForceLoop(cfg.force)
        self.temp = TemperatureLoop(cfg.temp)
        self.chuck = PID(cfg.chuck_kp, cfg.chuck_ki, 0.0, cfg.temp.period_s, Limits(0.0, 1.0))
        self.every_force = max(1, round(cfg.force.period_s / cfg.base_dt_s))
        self.every_temp = max(1, round(cfg.temp.period_s / cfg.base_dt_s))
        self.mode = "IDLE"
        self.alarms = {}                 # 코드 → 처음 올라온 시각 [s]
        self.trips = set()
        self.v_mm_s = 0.0
        self.heater_duty = 0.0
        self.chuck_duty = 0.0
        self.sw_stop_request = False
        self.retreat_target_mm = None
        self._force_active = False
        self._cmd0_since = None
        self._t_min_since_cmd0 = None
        self.rtt_s = 0.0
        self.loop_calls = {"force": 0, "temp": 0}

    # ------------------------------------------------------------------ 도우미
    def _alarm(self, code):
        self.alarms.setdefault(code, self.k * self.cfg.base_dt_s)

    def reset(self):
        """시퀀서 RESET 후: 래치된 펌웨어 감시를 지운다 (원인이 남아 있으면 다음 틱에 다시 걸림)."""
        self.trips.clear()
        self.alarms.clear()
        self.sw_stop_request = False
        self.retreat_target_mm = None
        self._cmd0_since = None
        self.mode = "IDLE"

    # ------------------------------------------------------------------ 1 ms
    def tick(self, sensors, setpoint):
        c, g = self.cfg, self.cfg.guard
        self.k += 1
        t_s = self.k * c.base_dt_s
        mode = setpoint.get("mode", "IDLE")
        if mode != self.mode and mode in MODES:
            self._enter(mode, sensors)
        f_meas = sensors["loadcell_n"]
        z = sensors["z_enc_mm"]
        tc1, tc2 = sensors["tc_tool_c"], sensors.get("tc_tool2_c", sensors["tc_tool_c"])

        # ---- 통신 지연 감시: 플랜트가 돌려준 명령 번호로 왕복 지연을 잰다
        echo = sensors.get("cmd_seq_echo")
        if echo:
            self.rtt_s = (self.k - echo) * c.base_dt_s
            if g.enabled and self.rtt_s > g.delay_stop_s:
                self.trips.add("DELAY"); self._alarm("A902")
            elif g.enabled and self.rtt_s > g.delay_warn_s:
                self._alarm("A901")

        # ---- 펌웨어 감시
        if g.enabled:
            if tc1 > g.overtemp_c or abs(tc1 - tc2) > g.tc_diff_c:
                self.trips.add("IL_OVERTEMP"); self._alarm("A003")
            if f_meas > g.overload_n and "IL_OVERLOAD" not in self.trips:
                self.trips.add("IL_OVERLOAD"); self._alarm("A005")
                self.retreat_target_mm = max(0.0, z - g.retreat_mm)
            # 히터 감시: 명령이 0 인데 계속 오르면 MOSFET 단락으로 본다
            if self.heater_duty == 0.0 and self.k > 1:
                if self._cmd0_since is None:
                    self._cmd0_since, self._t_min_since_cmd0 = t_s, tc1
                self._t_min_since_cmd0 = min(self._t_min_since_cmd0, tc1)
                if t_s - self._cmd0_since > g.heater_watch_s and tc1 - self._t_min_since_cmd0 > g.heater_watch_k:
                    self.trips.add("HEATER_WATCH"); self._alarm("A010"); self.sw_stop_request = True
            else:
                self._cmd0_since = None

        hw_heat_ok = sensors.get("sr_heat_ok", True)
        hw_stop_ok = sensors.get("sr_stop_ok", True)
        safe = self.mode == "SAFE" or bool(self.trips & {"IL_OVERTEMP", "HEATER_WATCH", "DELAY"}) or not hw_stop_ok

        # ---- 하중 / 위치 (1 ms)
        if self.k % self.every_force == 0:
            self.loop_calls["force"] += 1
            if self.retreat_target_mm is not None or (safe and self._force_active) or "DELAY" in self.trips:
                tgt = self.retreat_target_mm if self.retreat_target_mm is not None else max(0.0, z - g.retreat_mm)
                self.retreat_target_mm = tgt
                self._force_active = False
                self.v_mm_s = _clamp(c.pos_kp * (tgt - z), -c.pos_vmax_mm_s, c.pos_vmax_mm_s)
            elif self.mode == "FORCE_CTRL":
                if not self._force_active:
                    if f_meas >= c.contact_n:                       # 접촉 → 하중 제어 인계 (범프리스)
                        self.force.reset(f_meas); self._force_active = True
                        self.v_mm_s = 0.0
                    else:                                           # 아직 공중: 천천히 내려감
                        self.v_mm_s = c.approach_vmax_mm_s
                if self._force_active:
                    self.v_mm_s = self.force.update(setpoint.get("force_set_n", 0.0), f_meas) * 1000.0
            elif self.mode == "POSITION":
                self.v_mm_s = _clamp(c.pos_kp * (setpoint.get("z_set_mm", z) - z), -c.pos_vmax_mm_s, c.pos_vmax_mm_s)
            else:
                self.v_mm_s = 0.0
            if not hw_stop_ok:
                self.v_mm_s = 0.0
            # IL_CAM_HEAD: 카메라가 들어와 있으면 안전 높이 아래로 내려가지 않음
            if g.enabled and sensors.get("cam_inserted") and self.v_mm_s > 0 and z >= g.cam_safe_mm:
                self.v_mm_s = 0.0
                self.trips.add("IL_CAM_HEAD"); self._alarm("A008")

        # ---- 온도 (10 ms)
        if self.k % self.every_temp == 0:
            self.loop_calls["temp"] += 1
            heat_allowed = (self.mode in ("TEMP_ONLY", "FORCE_CTRL", "POSITION")) and not safe and hw_heat_ok
            if heat_allowed:
                self.heater_duty = self.temp.update(setpoint.get("t_set_c", 25.0), tc1)
                self.chuck_duty = self.chuck.update(setpoint.get("t_chuck_set_c", 25.0), sensors["tc_chuck_c"])
            else:
                self.heater_duty = self.chuck_duty = 0.0
                self.temp.reset(tc1)                 # 차단 중 적분이 쌓이지 않게
                self.chuck.reset()

        n2 = setpoint.get("coolant_n2_on", False) or safe
        cam = bool(setpoint.get("camera_in", False)) and not safe     # [추가 최인수] 2시야 카메라 진입 명령
        return {
            "camera_in": cam,
            "seq": self.k,
            "heater_duty": self.heater_duty, "chuck_heater_duty": self.chuck_duty,
            "z_vel_cmd_mm_s": self.v_mm_s,
            "gas_valve": setpoint.get("gas_mode", "OFF"), "pump_on": setpoint.get("pump_on", False),
            "coolant_n2_on": n2, "sw_stop_request": self.sw_stop_request,
        }

    def _enter(self, mode, sensors):
        if mode == "FORCE_CTRL":
            # [수정 최인수] 시퀀서가 접촉을 확인한 뒤 들어오는 경우: 잡음으로 한 번 기준 아래로 읽혀도
            # 다시 하강하지 않도록, 기준의 절반 이상이면 즉시 하중 제어로 인계
            f = sensors["loadcell_n"]
            self._force_active = f >= 0.5 * self.cfg.contact_n
            if self._force_active:
                self.force.reset(f)
        if mode in ("TEMP_ONLY", "FORCE_CTRL") and self.mode in ("IDLE", "SAFE"):
            self.temp.reset(sensors["tc_tool_c"]); self.chuck.reset()
        self.mode = mode

    def status(self):
        return {"mode": self.mode, "trips": sorted(self.trips), "alarms": dict(self.alarms), "rtt_ms": self.rtt_s * 1e3,
                "force_active": self._force_active, "sw_stop_request": self.sw_stop_request}
