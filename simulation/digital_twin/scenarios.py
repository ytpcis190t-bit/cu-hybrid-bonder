"""폐루프 시험 시나리오: 플랜트(디지털 트윈) + 제어 루프를 1 ms 기본 틱으로 함께 돌린다.

중간고사 24쪽 결과를 재현·확인하는 용도이고, 테스트와 보고서 그림에서 쓴다.
SIL 펌웨어(작업 13번)가 생기면 이 반복문이 펌웨어 tick() 으로 바뀐다.
"""
from dataclasses import dataclass, replace

import numpy as np

from software.control.loops import ForceLoop, ForceLoopConfig, TemperatureLoop, TempLoopConfig

from .force_axis import ForceAxis, ForceAxisParams
from .thermal import HeadThermal, HeadThermalParams, Thermocouple

BASE_DT_S = 0.001


@dataclass
class StepResult:
    t_s: np.ndarray
    y: np.ndarray           # 실제값 (하중 [N] 또는 툴 온도 [°C])
    y_meas: np.ndarray      # 측정값
    u: np.ndarray           # 제어 출력
    setpoint: float

    def overshoot(self):
        return float(self.y.max() - self.setpoint)

    def hold_band(self, after_s):
        """after_s 이후 실제값의 최대 편차 (±값)."""
        seg = self.y[self.t_s >= after_s]
        return float(np.max(np.abs(seg - self.setpoint)))

    def diverged(self, limit, last_s=0.3):
        """마지막 last_s 구간에서 설정값 대비 편차가 limit 를 넘거나 수치가 깨지면 발산으로 본다."""
        if np.any(~np.isfinite(self.y)):
            return True
        seg = self.y[self.t_s >= self.t_s[-1] - last_s]
        return bool(np.max(np.abs(seg - self.setpoint)) > limit)


def run_force_step(setpoint_n=44.0, duration_s=1.5, delay_s=0.005,
                   loop_cfg: ForceLoopConfig = ForceLoopConfig(), t_tool_c=25.0,
                   tool_heating=None, seed=0):
    """접촉 상태(하중 0 N)에서 하중 설정값을 계단으로 준다.

    tool_heating: None 이면 툴 온도 고정, (t0_c, t1_c, ramp_s) 이면 그 사이를 선형 가열 (열팽창 외란 시험).
    """
    rng = np.random.default_rng(seed)
    axis = ForceAxis(replace(ForceAxisParams(), transport_delay_s=delay_s), dt_s=BASE_DT_S, rng=rng)
    loop = ForceLoop(loop_cfg)
    loop.reset(0.0)
    every = max(1, int(round(loop.period_s / BASE_DT_S)))
    n = int(round(duration_s / BASE_DT_S))
    t = np.arange(n) * BASE_DT_S
    y = np.empty(n); ym = np.empty(n); u = np.empty(n)
    v_cmd = 0.0
    for k in range(n):
        if tool_heating is None:
            temp = t_tool_c
        else:
            t0, t1, ramp = tool_heating
            temp = t0 + (t1 - t0) * min(1.0, t[k] / ramp)
        meas = axis.read_loadcell()
        if k % every == 0:
            v_cmd = loop.update(setpoint_n, meas)
        f = axis.step(v_cmd, temp)
        y[k], ym[k], u[k] = f, meas, v_cmd
        if not np.isfinite(f) or abs(f) > 1e4:
            y[k:], ym[k:], u[k:] = np.inf, np.inf, v_cmd
            break
    return StepResult(t, y, ym, u, setpoint_n)


def run_open_loop_heatup(target_c=400.0, duty=1.0, max_s=20.0):
    """히터 최대 출력으로 가열해서 목표 온도 도달 시간을 잰다 [s]."""
    head = HeadThermal()
    t = 0.0
    while head.t_tool_c < target_c and t < max_s:
        head.step(BASE_DT_S, duty)
        t += BASE_DT_S
    return t


def run_cooldown(t_start_c=400.0, t_end_c=100.0, max_s=200.0):
    """N₂ 냉각 ON, 히터 OFF 로 t_start → t_end 까지 걸리는 시간 [s]."""
    head = HeadThermal(t0_c=t_start_c)
    head.t_heater_c = t_start_c
    t = 0.0
    while head.t_tool_c > t_end_c and t < max_s:
        head.step(BASE_DT_S, 0.0, n2_on=True)
        t += BASE_DT_S
    return t


def run_temperature_profile(target_c=250.0, duration_s=20.0,
                            loop_cfg: TempLoopConfig = TempLoopConfig(), seed=0):
    """상온에서 목표 온도까지 온도 루프로 승온·유지한다."""
    rng = np.random.default_rng(seed)
    head = HeadThermal()
    tc = Thermocouple(rng=rng)
    loop = TemperatureLoop(loop_cfg)
    loop.reset(head.t_tool_c)
    every = max(1, int(round(loop.period_s / BASE_DT_S)))
    n = int(round(duration_s / BASE_DT_S))
    t = np.arange(n) * BASE_DT_S
    y = np.empty(n); ym = np.empty(n); u = np.empty(n)
    duty = 0.0
    for k in range(n):
        meas = tc.read(BASE_DT_S, head.t_tool_c)
        if k % every == 0:
            duty = loop.update(target_c, meas)
        head.step(BASE_DT_S, duty)
        y[k], ym[k], u[k] = head.t_tool_c, meas, duty
    return StepResult(t, y, ym, u, target_c)
