"""공정 시퀀서 — 작업 6·7·8번, 인터페이스 규약 4·5·6·8·9장.

10 ms 마다 tick(sensors, fw) 를 부르면 다음 Setpoint 를 돌려준다.
장비(MachineBackend)와는 Setpoint / Sensors / FirmwareStatus 로만 이야기한다.

    IDLE → LOADLOCK_PURGE → REDUCTION → ALIGN → TACK → PUMPDOWN → BOND → COOL → UNLOAD → DONE
      ↑                                                                                 │
      └──────────────────────────── RESET ← FAULT ← (인터록 · 시간 초과 · ESTOP) ──────┘
"""
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Callable, Optional

import numpy as np

from software.firmware_sil.signals import FirmwareStatus, GasMode, Mode, Sensors, Setpoint

from .alarms import AlarmManager, Level
from .interlocks import IL_ALARM, InterlockConfig, evaluate, status_table
from .logger import ProcessLogger
from .recipe import Cmd, Recipe, validate


class Step(str, Enum):
    IDLE = "IDLE"
    LOADLOCK_PURGE = "LOADLOCK_PURGE"
    REDUCTION = "REDUCTION"
    ALIGN = "ALIGN"
    TACK = "TACK"
    PUMPDOWN = "PUMPDOWN"
    BOND = "BOND"
    COOL = "COOL"
    UNLOAD = "UNLOAD"
    DONE = "DONE"
    FAULT = "FAULT"


# 원인이 계속 남아 있을 수 있는 알람 (인터록). 나머지는 사건성 알람.
_CONDITION_CODES = set(IL_ALARM.values()) - {"A007", "A009"}

RUNNING_STEPS = {Step.LOADLOCK_PURGE, Step.REDUCTION, Step.ALIGN, Step.TACK, Step.PUMPDOWN,
                 Step.BOND, Step.COOL, Step.UNLOAD}
PAUSABLE_STEPS = {Step.LOADLOCK_PURGE, Step.REDUCTION, Step.ALIGN}
QTIME_STEPS = {Step.ALIGN, Step.TACK, Step.PUMPDOWN}


@dataclass
class SeqConfig:
    period_s: float = 0.010
    temp_tol_c: float = 2.0               # 목표 온도 도달 판정
    reduce_heat_timeout_s: float = 60.0   # A201
    bond_heat_timeout_s: float = 60.0     # A202
    align_settle_s: float = 0.3           # 측정 사이 스테이지 이동·정착 시간
    align_max_attempts: int = 3           # A301
    z_contact_nominal_mm: float = 60.0    # 티칭된 접촉 높이 [확인]
    approach_gap_mm: float = 0.1          # 빠른 접근 후 남겨 둘 간격
    touchdown_speed_mm_s: float = 0.02    # 접촉 탐색 속도 (20 µm/s)
    touchdown_timeout_s: float = 20.0     # A303
    contact_detect_n: float = 0.3
    force_ramp_s: float = 0.5             # 하중 설정값 램프 (규약 운용 기본)
    tack_tol_n: float = 0.3
    tack_hold_s: float = 2.0
    tack_timeout_s: float = 10.0          # A302
    vacuum_target_torr: float = 1e-3
    pumpdown_timeout_s: float = 300.0     # A401 (배기 곡선 τ 9.4 s → 10⁻³ Torr 약 133 s, 규약 7.3)
    cool_timeout_s: float = 120.0         # A501
    lift_after_release_mm: float = 2.0
    unload_done_z_mm: float = 1.0
    yield_wafers: int = 100


@dataclass
class ProcessState:
    """HMI 로 보내는 상태 (규약 5.1)."""
    t_s: float
    step: str
    step_progress: float
    t_tool_c: float
    t_chuck_c: float
    t_set_c: Optional[float]
    force_n: float
    force_set_n: float
    z_mm: float
    p_chamber_torr: float
    gas_mode: str
    qtime_elapsed_s: Optional[float]
    align: Optional[dict]
    interlocks: dict
    alarms: list
    yield_pred: Optional[dict]
    paused: bool
    sim_speed: int
    recipe: dict
    message: str = ""


class ProcessSequencer:
    def __init__(self, recipe: Recipe = None, aligner=None,
                 yield_fn: Optional[Callable] = None, logger: ProcessLogger = None,
                 cfg: SeqConfig = SeqConfig(), il_cfg: InterlockConfig = InterlockConfig()):
        self.cfg = cfg
        self.il_cfg = il_cfg
        self.recipe = recipe or Recipe()
        self.aligner = aligner
        self.yield_fn = yield_fn
        self.logger = logger or ProcessLogger(enabled=False)
        self.alarms = AlarmManager()
        self.inject_hook: Optional[Callable[[str], None]] = None   # 런타임이 장비 고장 주입 함수를 연결
        self.clear_hook: Optional[Callable[[], None]] = None
        self.sim_speed = 1
        self._reset_run_state()
        self.step = Step.IDLE
        self.t_s = 0.0
        self.sensors = Sensors()
        self.fw = FirmwareStatus()
        self.sp = Setpoint()
        self.trips = {}
        self.cause_trips = {}
        self.message = "대기"

    # ── 내부 상태 ─────────────────────────────────────────
    def _reset_run_state(self):
        self.step_elapsed = 0.0
        self.sub = ""
        self.sub_t = 0.0
        self.paused = False
        self.stop_requested = False
        self.qtime_start = None
        self.qtime_offset_s = 0.0
        self.requalify_count = 0
        self.align_attempts = 0
        self.align_result = None
        self.yield_result = None
        self.force_cmd = 0.0
        self.force_target = 0.0
        self.hold_t = None
        self.z_hold_mm = 0.0
        self._pending_events = []
        self._fw_seen = getattr(self, "_fw_seen", set())   # [수정 rc3] RESET 때 비우지 않음 (아래에서 정리)

    def _goto(self, step: Step, why=""):
        if getattr(self, "_skipped_in_step", 0.0) > 0:
            self._event(f"정상상태 빨리감기 합계 {self._skipped_in_step:.0f} s ({self.step.value})")
        self._skipped_in_step = 0.0
        self._event(f"{self.step.value}→{step.value}" + (f" ({why})" if why else ""))
        self.step = step
        self.step_elapsed = 0.0
        self.sub = ""
        self.sub_t = 0.0
        self.hold_t = None

    def _sub(self, name):
        self.sub = name
        self.sub_t = 0.0

    def _event(self, text, alarm_code=""):
        self._pending_events.append((text, alarm_code))

    def _alarm(self, code, detail=""):
        a = self.alarms.raise_(code, self.t_s, detail)
        if a is not None and code not in _CONDITION_CODES:
            a.active = False            # 사건성 알람 (시간 초과 · Q-time 재초과 · 명령 오류): 확인만 하면 해소
        if a is not None:
            self._event(a.msg, code)
            if a.level >= Level.FAULT and self.step != Step.FAULT:
                self._enter_fault(code)
        return a

    def _enter_fault(self, code):
        self.z_hold_mm = self.sensors.z_enc_mm
        self._goto(Step.FAULT, code)
        self.message = f"FAULT {code}"

    @property
    def qtime_elapsed_s(self):
        if self.qtime_start is None:
            return None
        return self.t_s - self.qtime_start + self.qtime_offset_s

    # ── 명령 (규약 4.2) ────────────────────────────────────
    def command(self, cmd: Cmd, arg=None):
        """HMI 명령. 처리 결과 (성공 여부, 메시지) 를 돌려준다."""
        cmd = Cmd(cmd)
        s = self.step
        if cmd == Cmd.LOAD_RECIPE:
            if s not in (Step.IDLE, Step.DONE):
                return self._reject(cmd)
            rec = arg if isinstance(arg, Recipe) else Recipe(**arg)
            errs = validate(rec)
            if errs:
                self._alarm("A101", "; ".join(errs))
                return False, "레시피 오류: " + "; ".join(errs)
            self.recipe = rec
            self._event(f"레시피 적용: {rec.name}")
            return True, "레시피 적용"
        if cmd == Cmd.START:
            if s not in (Step.IDLE, Step.DONE):
                return self._reject(cmd)
            errs = validate(self.recipe)
            if errs:
                self._alarm("A101", "; ".join(errs))
                return False, "레시피 오류"
            self._reset_run_state()
            if self.aligner is not None and hasattr(self.aligner, "reset"):
                self.aligner.reset()                 # 새 시편
            self.logger.open(self.recipe.name)
            self._goto(Step.LOADLOCK_PURGE, "START")
            self.message = "공정 시작"
            return True, "시작"
        if cmd == Cmd.PAUSE:
            if s not in PAUSABLE_STEPS:
                return self._reject(cmd)
            self.paused = True
            self._event("일시정지")
            return True, "일시정지"
        if cmd == Cmd.RESUME:
            if not self.paused:
                return self._reject(cmd)
            self.paused = False
            self._event("재개")
            return True, "재개"
        if cmd == Cmd.STOP:
            if s not in RUNNING_STEPS:
                return self._reject(cmd)
            self.stop_requested = True
            self.paused = False
            self._event("정지 요청")
            if s in (Step.LOADLOCK_PURGE, Step.ALIGN) and self.sensors.tc_tool_c < 60:
                self._goto(Step.UNLOAD, "STOP")
            elif s not in (Step.COOL, Step.UNLOAD):
                self._goto(Step.COOL, "STOP")
            return True, "정지 중 (냉각 후 언로드)"
        if cmd == Cmd.ESTOP:
            self._alarm("A001", "HMI 비상정지")
            return True, "비상정지"
        if cmd == Cmd.ACK_ALARM:
            self.alarms.ack(arg)
            self._event(f"알람 확인 {arg or '전체'}")
            return True, "알람 확인"
        if cmd == Cmd.RESET:
            if s != Step.FAULT:
                return self._reject(cmd)
            blocking = self.alarms.blocking()
            hw = set(self.fw.hw_trips)              # HW 입력이 아직 열려 있으면 안전 릴레이가 안 붙음
            cause = getattr(self, "cause_trips", {})
            if blocking or cause or hw:
                codes = sorted({a.code for a in blocking} | {IL_ALARM[t] for t in cause}
                               | {IL_ALARM[t] for t in hw})
                msg = "리셋 불가: " + ", ".join(codes) + " (확인 안 됨 또는 원인 남아 있음)"
                self._event(msg)
                return False, msg
            self.alarms.purge_cleared()
            self.logger.summary({"result": "FAULT 후 리셋", "t_s": self.t_s})
            self.logger.close()
            self._reset_run_state()
            self._goto(Step.IDLE, "RESET")
            self.message = "리셋 완료"
            return True, "리셋"
        if cmd == Cmd.SET_SIM_SPEED:
            if int(arg) not in (1, 10, 60):
                return False, "배속은 1, 10, 60 중 하나"
            self.sim_speed = int(arg)
            return True, f"배속 {self.sim_speed}×"
        if cmd == Cmd.INJECT_FAULT:
            self._event(f"고장 주입: {arg}")
            if arg == "qtime_delay":
                self.qtime_offset_s += self.recipe.qtime_limit_min * 60 + 30
                return True, "Q-time 지연 주입"
            if self.inject_hook is None:
                return False, "장비가 연결되지 않음"
            self.inject_hook(arg)
            return True, f"고장 주입: {arg}"
        if cmd == Cmd.CLEAR_FAULTS:
            if self.clear_hook is None:
                return False, "장비가 연결되지 않음"
            self.qtime_offset_s = 0.0
            self.clear_hook()
            self._event("고장 원인 제거")
            return True, "고장 원인 제거 — 알람 확인 후 RESET"
        if cmd == Cmd.TOOL_CHANGE:
            if s not in (Step.IDLE, Step.DONE, Step.FAULT):
                return self._reject(cmd)
            if self.sensors.tc_tool_c >= self.il_cfg.tool_hot_c:
                self._alarm("A009", f"툴 {self.sensors.tc_tool_c:.0f} °C")
                return False, "툴 고온 — 교체 잠금"
            self._event("툴 교체 허용")
            return True, "툴 교체 가능"
        return False, "알 수 없는 명령"

    def _reject(self, cmd):
        self._alarm("A102", f"{cmd.value} @ {self.step.value}")
        return False, f"{self.step.value} 단계에서는 {cmd.value} 불가"

    # ── 주기 실행 ─────────────────────────────────────────
    def tick(self, t_s: float, sensors: Sensors, fw: FirmwareStatus) -> Setpoint:
        self.t_s = t_s
        self.sensors = sensors
        self.fw = fw
        dt = self.cfg.period_s
        if not self.paused:
            self.step_elapsed += dt
            self.sub_t += dt
        self._check_interlocks()
        if fw.loop_overrun:
            self._alarm("A904")
        for code in fw.fw_alarms:                     # 펌웨어 감시 알람 (새로 생긴 것만)
            if code not in self._fw_seen:
                self._fw_seen.add(code)
                self._alarm(code, "펌웨어")
        # [수정 최인수 v1.0-rc3] 펌웨어가 더 이상 보고하지 않는 알람만 잊는다. 전에는 RESET 때 비워서,
        # 통신 지연(5 ms) 동안 남아 있던 옛 상태의 A010 이 RESET 직후 다시 올라와 FAULT 로 돌아갔다.
        self._fw_seen &= set(fw.fw_alarms)
        try:
            sp = self._run_step(dt)
        except Exception as e:  # 시퀀서 내부 예외도 안전하게 FAULT 로
            self._alarm("A905", repr(e))
            sp = self._safe_setpoint()
        self.sp = sp
        self._log()
        return sp

    def _check_interlocks(self):
        running = self.step in RUNNING_STEPS
        trips = evaluate(self.sensors, self.fw, self.il_cfg, running=running)
        cause = evaluate(self.sensors, self.fw, self.il_cfg, running=running, include_fw=False)
        # [수정 최인수 v1.0-rc2] 펌웨어 래치만 남은 트립(원인은 사라짐)은 래치 1회당 알람 1건.
        # 전에는 알람 확인 후 매 틱 같은 알람이 새로 쌓여 RESET 이 거부됐다 (A010 · A005 등).
        fw_alarmed = getattr(self, "_fw_alarmed", set())
        for il, detail in trips.items():
            if il in cause or il not in fw_alarmed:
                self._alarm(IL_ALARM[il], detail)
                fw_alarmed.add(il)
        self._fw_alarmed = {il for il in fw_alarmed if il in trips}   # 래치가 풀리면 잊음
        for il, code in IL_ALARM.items():           # 원인이 사라진 인터록 알람은 '해소'로 표시
            if il not in cause and il not in ("IL_QTIME", "IL_TOOL_HOT"):
                self.alarms.clear_condition(code)
        self.trips = trips
        self.cause_trips = cause
        # Q-time (규약 8장 IL_QTIME): 본딩 전 단계에서 한계를 넘으면 재환원
        q = self.qtime_elapsed_s
        if self.step in QTIME_STEPS and q is not None and q > self.recipe.qtime_limit_min * 60:
            if self.requalify_count >= 1:
                self._alarm("A903", f"{q / 60:.1f} min")
            else:
                self.requalify_count += 1
                self._alarm("A007", f"{q / 60:.1f} min")
                self.alarms.clear_condition("A007")
                self.qtime_start = None
                self.qtime_offset_s = 0.0
                self.force_cmd = 0.0
                self._goto(Step.REDUCTION, "Q-time 초과 → 재환원")

    # ── 단계별 동작 (규약 6장) ─────────────────────────────
    def _run_step(self, dt) -> Setpoint:
        r, c, s = self.recipe, self.cfg, self.sensors
        st = self.step

        if st in (Step.IDLE, Step.DONE):
            return Setpoint(mode=Mode.IDLE, gas_mode=GasMode.N2_PURGE if st == Step.DONE else GasMode.OFF)

        if st == Step.FAULT:
            return self._safe_setpoint()

        if st == Step.LOADLOCK_PURGE:
            self.message = "로드락 N₂ 퍼지"
            if self.step_elapsed >= r.purge_time_s:
                self._goto(Step.REDUCTION)
            return Setpoint(mode=Mode.IDLE, gas_mode=GasMode.N2_PURGE)

        if st == Step.REDUCTION:
            # 헤드가 내려가 있으면 (재환원) 먼저 올린다
            if s.z_enc_mm > c.unload_done_z_mm and self.sub in ("", "lift"):
                self._sub("lift")
                self.message = "재환원 전 헤드 상승"
                return Setpoint(mode=Mode.POSITION, z_set_mm=0.0, t_set_c=r.reduce_temp_c,
                                t_chuck_set_c=r.reduce_temp_c, gas_mode=GasMode.N2H2_4PCT,
                                coolant_n2_on=False)
            if self.sub in ("", "lift"):
                self._sub("heat")
            if self.sub == "heat":
                self.message = f"환원: {r.reduce_temp_c:.0f} °C 승온"
                if abs(s.tc_tool_c - r.reduce_temp_c) <= c.temp_tol_c:
                    self._sub("hold")
                elif self.sub_t > c.reduce_heat_timeout_s:
                    self._alarm("A201")
            if self.sub == "hold":
                left = r.reduce_time_s - self.sub_t
                self.message = f"환원 유지 ({max(left, 0):.0f} s 남음)"
                if left <= 0:
                    self.qtime_start = self.t_s
                    self.align_attempts = 0
                    self._goto(Step.ALIGN)
            return Setpoint(mode=Mode.TEMP_ONLY, t_set_c=r.reduce_temp_c,
                            t_chuck_set_c=r.reduce_temp_c, gas_mode=GasMode.N2H2_4PCT)

        sp_hot = dict(t_set_c=r.reduce_temp_c, t_chuck_set_c=r.reduce_temp_c,
                      gas_mode=GasMode.N2H2_4PCT)

        if st == Step.ALIGN:
            if self.sub == "":
                self._sub("cam_in")
            if self.sub == "cam_in":
                self.message = "카메라 진입"
                if s.cam_inserted:
                    self._sub("measure")
                return Setpoint(mode=Mode.POSITION, z_set_mm=0.0, camera_in=True, **sp_hot)
            if self.sub == "measure" and self.sub_t >= c.align_settle_s and not self.paused:
                self.align_attempts += 1
                res = self.aligner.measure() if self.aligner else {"dx_um": 0.0, "dy_um": 0.0,
                                                                     "dtheta_deg": 0.0, "ok": True}
                self.align_result = {**res, "attempt": self.align_attempts}
                self._event(f"정렬 {self.align_attempts}회: dx {res['dx_um']:+.2f} µm, "
                            f"dy {res['dy_um']:+.2f} µm, dθ {res['dtheta_deg']:+.4f}°, "
                            f"{'OK' if res['ok'] else 'NG'}")
                if res["ok"]:
                    self._sub("cam_out")
                elif self.align_attempts >= c.align_max_attempts:
                    self._alarm("A301")
                else:
                    if self.aligner:
                        self.aligner.correct(res)
                    self._sub("measure")
            if self.sub == "cam_out":
                self.message = "카메라 후퇴"
                if not s.cam_inserted:
                    self._goto(Step.TACK)
                return Setpoint(mode=Mode.POSITION, z_set_mm=0.0, camera_in=False, **sp_hot)
            self.message = f"정렬 측정 {self.align_attempts + 1}회차"
            return Setpoint(mode=Mode.POSITION, z_set_mm=0.0, camera_in=True, **sp_hot)

        if st == Step.TACK:
            return self._tack(dt, sp_hot)

        if st == Step.PUMPDOWN:
            self.message = f"배기 ({s.p_chamber_torr:.2e} Torr)"
            if s.p_chamber_torr <= c.vacuum_target_torr:
                self.force_target = r.bond_force_n
                self._goto(Step.BOND)
            elif self.step_elapsed > c.pumpdown_timeout_s:
                self._alarm("A401", f"{s.p_chamber_torr:.2e} Torr")
            return Setpoint(mode=Mode.FORCE_CTRL, force_set_n=self._ramp_force(r.tack_force_n, dt),
                            t_set_c=r.reduce_temp_c, t_chuck_set_c=r.reduce_temp_c,
                            gas_mode=GasMode.OFF, pump_on=True)

        if st == Step.BOND:
            if self.step_elapsed < dt * 1.5:
                self.qtime_start = None          # 본딩 시작 → Q-time 종료
                self._event(f"본딩 시작: {r.bond_temp_c:.0f} °C, {r.bond_force_n:.0f} N")
            t_chuck = r.bond_temp_c - r.delta_t_tool_chuck_k
            if self.hold_t is None:
                self.message = f"본딩: {r.bond_temp_c:.0f} °C 승온"
                if abs(s.tc_tool_c - r.bond_temp_c) <= c.temp_tol_c:
                    self.hold_t = 0.0
                elif self.step_elapsed > c.bond_heat_timeout_s:
                    self._alarm("A202")
            else:
                self.hold_t += 0 if self.paused else dt
                left = r.bond_time_min * 60 - self.hold_t
                self.message = f"본딩 유지 ({max(left, 0) / 60:.1f} min 남음)"
                if left <= 0:
                    self._event("본딩 완료")
                    self._goto(Step.COOL)
            return Setpoint(mode=Mode.FORCE_CTRL, force_set_n=self._ramp_force(r.bond_force_n, dt),
                            t_set_c=r.bond_temp_c, t_chuck_set_c=t_chuck,
                            gas_mode=GasMode.OFF, pump_on=True)

        if st == Step.COOL:
            return self._cool(dt)

        if st == Step.UNLOAD:
            self.message = "헤드 상승 · 벤트 · 언로드"
            if s.z_enc_mm <= c.unload_done_z_mm and self.sub == "":
                self._sub("finish")
                if self.stop_requested:
                    self.logger.summary({"result": "STOP", "t_s": self.t_s})
                    self.logger.close()
                    self._goto(Step.IDLE, "정지 완료")
                    self.message = "정지 완료"
                    return Setpoint(mode=Mode.IDLE)
                self._finish_run()
                self._goto(Step.DONE)
                return Setpoint(mode=Mode.IDLE, gas_mode=GasMode.N2_PURGE)
            return Setpoint(mode=Mode.POSITION, z_set_mm=0.0, gas_mode=GasMode.N2_PURGE,
                            coolant_n2_on=True)

        raise RuntimeError(f"처리하지 않은 단계 {st}")

    def _tack(self, dt, sp_hot):
        r, c, s = self.recipe, self.cfg, self.sensors
        if self.sub == "":
            self._sub("approach")
        if self.sub == "approach":
            target = c.z_contact_nominal_mm - c.approach_gap_mm
            self.message = "가접합: 빠른 접근"
            if abs(s.z_enc_mm - target) < 0.005:
                self.z_hold_mm = s.z_enc_mm
                self._sub("touchdown")
            return Setpoint(mode=Mode.POSITION, z_set_mm=target, **sp_hot)
        if self.sub == "touchdown":
            self.message = "가접합: 접촉 탐색 (20 µm/s)"
            if s.loadcell_n >= c.contact_detect_n:
                self._event(f"접촉 감지 Z {s.z_enc_mm:.3f} mm")
                self.force_cmd = s.loadcell_n
                self._sub("press")
            elif self.sub_t > c.touchdown_timeout_s:
                self._alarm("A303")
            else:
                self.z_hold_mm += c.touchdown_speed_mm_s * dt
                return Setpoint(mode=Mode.POSITION, z_set_mm=self.z_hold_mm, **sp_hot)
        # press
        self.message = f"가접합: {r.tack_force_n:.0f} N"
        f_cmd = self._ramp_force(r.tack_force_n, dt)
        if abs(s.loadcell_n - r.tack_force_n) <= c.tack_tol_n and f_cmd == r.tack_force_n:
            self.hold_t = (self.hold_t or 0.0) + dt
            if self.hold_t >= c.tack_hold_s:
                self._goto(Step.PUMPDOWN)
        else:
            self.hold_t = 0.0
            if self.sub_t > c.tack_timeout_s:
                self._alarm("A302", f"{s.loadcell_n:.2f} N")
        return Setpoint(mode=Mode.FORCE_CTRL, force_set_n=f_cmd, **sp_hot)

    def _cool(self, dt):
        r, c, s = self.recipe, self.cfg, self.sensors
        if self.sub == "":
            self._sub("release")
        if self.sub == "release":
            self.message = "하중 해제"
            f_cmd = self._ramp_force(0.0, dt)
            if f_cmd == 0.0 and s.loadcell_n < c.contact_detect_n:
                self.z_hold_mm = max(0.0, s.z_enc_mm - c.lift_after_release_mm)
                self._sub("cool")
            elif s.z_enc_mm < c.z_contact_nominal_mm - 1:   # 이미 떨어져 있음
                self.z_hold_mm = s.z_enc_mm
                self._sub("cool")
            else:
                return Setpoint(mode=Mode.FORCE_CTRL, force_set_n=f_cmd, coolant_n2_on=True,
                                gas_mode=GasMode.OFF, pump_on=True)
        self.message = f"냉각 ({s.tc_tool_c:.0f} → {r.cool_target_c:.0f} °C)"
        if s.tc_tool_c <= r.cool_target_c:
            self._goto(Step.UNLOAD)
        elif self.sub_t > c.cool_timeout_s:
            self._alarm("A501")
        return Setpoint(mode=Mode.POSITION, z_set_mm=self.z_hold_mm, coolant_n2_on=True,
                        gas_mode=GasMode.OFF, pump_on=True)

    def _ramp_force(self, target, dt):
        """하중 설정값을 force_ramp_s 동안 선형으로 바꾼다."""
        rate = max(self.recipe.bond_force_n, 1.0) / self.cfg.force_ramp_s
        self.force_cmd += float(np.clip(target - self.force_cmd, -rate * dt, rate * dt))
        return self.force_cmd

    def _safe_setpoint(self):
        return Setpoint(mode=Mode.SAFE, coolant_n2_on=True, camera_in=False,
                        gas_mode=GasMode.OFF if "IL_H2_LEAK" in self.trips else GasMode.N2_PURGE)

    def _finish_run(self):
        r = self.recipe
        if self.yield_fn is not None:
            self.yield_result = self.yield_fn(r)
        summary = {"result": "DONE", "t_s": round(self.t_s, 2), "recipe": r.to_dict(),
                   "align": self.align_result,
                   "yield": None if not self.yield_result else round(self.yield_result["yield"], 4)}
        self.logger.summary(summary)
        self.logger.close()
        self.message = "완료" + (f" — 예측 수율 {self.yield_result['yield'] * 100:.1f} %"
                                if self.yield_result else "")

    # ── 정상상태 빨리감기 (HMI 배속용) ─────────────────────
    def skippable_s(self, margin_s=2.0):
        """지금 건너뛰어도 되는 시간 [s]. 온도·하중이 이미 안정된 유지 구간에서만 0 보다 크다.

        끝나기 margin_s 전까지만 건너뛰어서, 단계가 바뀌는 순간은 항상 1 ms 동역학으로 계산한다.
        """
        if self.paused or self.trips:
            return 0.0
        r, s, sp = self.recipe, self.sensors, self.sp
        if sp.t_set_c is None or abs(s.tc_tool_c - sp.t_set_c) > self.cfg.temp_tol_c:
            return 0.0                                   # 온도가 흔들리면 빨리감기 안 함
        if self.step == Step.REDUCTION and self.sub == "hold":
            rem = r.reduce_time_s - self.sub_t
        elif self.step == Step.BOND and self.hold_t is not None:
            if abs(s.loadcell_n - sp.force_set_n) > 1.0:
                return 0.0
            rem = r.bond_time_min * 60 - self.hold_t
        else:
            return 0.0
        return max(0.0, rem - margin_s)

    def skip(self, sec):
        """유지 타이머를 sec 만큼 앞당긴다 (skippable_s 이하로만 호출)."""
        if self.step == Step.REDUCTION:
            self.sub_t += sec
        elif self.step == Step.BOND:
            self.hold_t += sec
        self.step_elapsed += sec
        self.t_s += sec
        if not getattr(self, "_skipped_in_step", 0.0):
            self._event(f"정상상태 빨리감기 시작 ({self.step.value}) — 온도·하중 안정 구간")
        self._skipped_in_step = getattr(self, "_skipped_in_step", 0.0) + sec

    # ── 출력 ──────────────────────────────────────────────
    def _log(self):
        s, sp = self.sensors, self.sp
        base = {"t_s": self.t_s, "step": self.step.value, "t_tool_c": s.tc_tool_c,
                "t_chuck_c": s.tc_chuck_c, "t_set_c": sp.t_set_c if sp.t_set_c is not None else "",
                "force_n": s.loadcell_n, "force_set_n": sp.force_set_n, "z_mm": s.z_enc_mm,
                "p_chamber_torr": s.p_chamber_torr, "gas_mode": sp.gas_mode.value,
                "qtime_elapsed_s": self.qtime_elapsed_s if self.qtime_elapsed_s is not None else "",
                "heater_duty": "", "event": "", "alarm_code": ""}
        if self.step in RUNNING_STEPS or self._pending_events:
            if self._pending_events:
                for text, code in self._pending_events:
                    self.logger.sample({**base, "event": text, "alarm_code": code})
            else:
                self.logger.sample(base)
        self._pending_events = []

    def state(self) -> ProcessState:
        s, sp, r = self.sensors, self.sp, self.recipe
        return ProcessState(
            t_s=self.t_s, step=self.step.value, step_progress=self._progress(),
            t_tool_c=s.tc_tool_c, t_chuck_c=s.tc_chuck_c, t_set_c=sp.t_set_c,
            force_n=s.loadcell_n, force_set_n=sp.force_set_n if sp.mode == Mode.FORCE_CTRL else 0.0,
            z_mm=s.z_enc_mm, p_chamber_torr=s.p_chamber_torr, gas_mode=sp.gas_mode.value,
            qtime_elapsed_s=self.qtime_elapsed_s, align=self.align_result,
            interlocks=status_table(self.trips), alarms=self.alarms.visible(),
            yield_pred=self.yield_result, paused=self.paused, sim_speed=self.sim_speed,
            recipe=r.to_dict(), message=self.message)

    def _progress(self):
        r, st = self.recipe, self.step
        if st == Step.LOADLOCK_PURGE:
            return min(1.0, self.step_elapsed / r.purge_time_s)
        if st == Step.REDUCTION and self.sub == "hold":
            return min(1.0, self.sub_t / r.reduce_time_s)
        if st == Step.BOND and self.hold_t is not None:
            return min(1.0, self.hold_t / (r.bond_time_min * 60))
        if st == Step.PUMPDOWN:
            p = max(self.sensors.p_chamber_torr, 1e-9)
            return float(np.clip(np.log(760 / p) / np.log(760 / self.cfg.vacuum_target_torr), 0, 1))
        if st == Step.DONE:
            return 1.0
        return 0.0
