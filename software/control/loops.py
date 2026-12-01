"""하중 루프와 온도 루프 — 중간고사 설계값을 기본으로 한 구성.

각 루프는 자기 주기(period_s)마다 update() 를 한 번 부르면 된다.
SIL 펌웨어(작업 13번)는 이 클래스들을 고정 주기로 호출하는 껍데기가 된다.
"""
from dataclasses import dataclass

import numpy as np

from .controllers import HeadThermalFeedforward, IPController, Limits, PIController, PID


def _clamp(x, lo, hi):
    """스칼라 범위 제한 (np.clip 보다 약 20배 빠름 — 1 ms 루프에서 매 틱 여러 번 부름)."""
    return lo if x < lo else hi if x > hi else float(x)


@dataclass
class ForceLoopConfig:
    period_s: float = 0.001
    kp: float = 4e-5          # m/s per N
    ki: float = 6e-4          # m/s per (N·s)
    v_limit_m_s: float = 0.02
    ramp_s: float = 0.0       # 설정값 램프 시간 (운용 기본 0.5 s, 시험은 계단 0 s)
    structure: str = "IP"     # "IP" (최종) 또는 "PI" (초기안)


# 중간고사 초기안: 10 ms PI, Kp 8×10⁻⁵ (Ki 는 자료에 없어 최종안과 같은 값으로 둠)
LEGACY_FORCE_LOOP = ForceLoopConfig(period_s=0.010, kp=8e-5, ki=6e-4, structure="PI")


class ForceLoop:
    """하중 설정값 [N] 과 로드셀 측정값 [N] → Z 속도 명령 [m/s]."""

    def __init__(self, cfg: ForceLoopConfig = ForceLoopConfig()):
        self.cfg = cfg
        lim = Limits(-cfg.v_limit_m_s, cfg.v_limit_m_s)
        if cfg.structure == "IP":
            self.ctrl = IPController(cfg.kp, cfg.ki, cfg.period_s, lim)
        elif cfg.structure == "PI":
            self.ctrl = PIController(cfg.kp, cfg.ki, cfg.period_s, lim)
        else:
            raise ValueError(cfg.structure)
        self._sp_now = 0.0

    @property
    def period_s(self):
        return self.cfg.period_s

    def reset(self, measured_n=0.0):
        if isinstance(self.ctrl, IPController):
            self.ctrl.reset(measured_n)
        else:
            self.ctrl.reset()
        self._sp_now = measured_n

    def update(self, setpoint_n, measured_n):
        if self.cfg.ramp_s > 0:
            rate = max(abs(setpoint_n), 1e-9) / self.cfg.ramp_s
            d = _clamp(setpoint_n - self._sp_now, -rate * self.period_s, rate * self.period_s)
            self._sp_now += d
        else:
            self._sp_now = setpoint_n
        return self.ctrl.update(self._sp_now, measured_n)


@dataclass
class TempLoopConfig:
    period_s: float = 0.010
    kp: float = 15.0          # W/K
    ki: float = 3.0           # W/(K·s)
    kd: float = 3.0           # W·s/K
    p_max_w: float = 1000.0
    ramp_c_s: float = 50.0    # 목표 온도 궤적 기울기 [°C/s]
    feedforward: bool = True
    ref_lag_s: float = 0.3    # PID 비교 기준의 지연 = 열전대 지연 0.3 s (2자유도 구조)
    approach_tau_s: float = 2.0  # 목표 근처에서 궤적을 지수적으로 감속 (히터에 쌓인 열로 인한 오버슈트 방지)


# 비교용: 궤적 감속·지연 보정 없이 램프 궤적 + 피드포워드 + PID 만 쓴 구성
LEGACY_TEMP_LOOP = TempLoopConfig(ref_lag_s=0.0, approach_tau_s=0.0)


class TemperatureLoop:
    """목표 온도 [°C] 와 열전대 측정값 [°C] → 히터 duty 0–1.

    목표 온도는 ramp_c_s 기울기의 궤적으로 바꿔 주고, 그 궤적에 대해 모델 피드포워드를 더한다.
    PID 는 궤적을 그대로 쓰지 않고, 열전대가 실제로 보여 줄 값(궤적을 ref_lag_s 만큼 지연시킨 값)과
    비교한다. 그래야 승온 중에 지연 때문에 생기는 오차가 적분에 쌓여 오버슈트가 나는 것을 막는다.
    """

    def __init__(self, cfg: TempLoopConfig = TempLoopConfig(), ff: HeadThermalFeedforward = None):
        self.cfg = cfg
        self.pid = PID(cfg.kp, cfg.ki, cfg.kd, cfg.period_s, Limits(0.0, cfg.p_max_w))
        self.ff = ff or HeadThermalFeedforward()
        self.t_ref_c = None

    @property
    def period_s(self):
        return self.cfg.period_s

    def reset(self, measured_c):
        self.pid.reset()
        self.t_ref_c = measured_c
        self.t_ref_lagged_c = measured_c

    def update(self, target_c, measured_c):
        if self.t_ref_c is None:
            self.reset(measured_c)
        dt = self.cfg.period_s
        err = target_c - self.t_ref_c
        max_rate = self.cfg.ramp_c_s
        if self.cfg.approach_tau_s > 0:
            max_rate = min(max_rate, abs(err) / self.cfg.approach_tau_s)
        step = _clamp(err, -max_rate * dt, max_rate * dt)
        self.t_ref_c += step
        if self.cfg.ref_lag_s > 0:
            self.t_ref_lagged_c += dt / self.cfg.ref_lag_s * (self.t_ref_c - self.t_ref_lagged_c)
        else:
            self.t_ref_lagged_c = self.t_ref_c
        ff_w = self.ff.power_w(self.t_ref_c, step / dt) if self.cfg.feedforward else 0.0
        power_w = self.pid.update(self.t_ref_lagged_c, measured_c, ff=ff_w)
        return power_w / self.cfg.p_max_w
