"""이산 시간 제어기: PID, I-P, 모델 피드포워드.

근거: 중간고사 24쪽과 발표 노트
    하중: 1 ms I-P, Kp 4×10⁻⁵ m/s/N, Ki 6×10⁻⁴ m/s/(N·s), 대역 약 13 Hz
          (초기안: 10 ms PI, Kp 8×10⁻⁵ → 통신 지연 5 ms 에서 발산)
    온도: 모델 역산 피드포워드 + PID (Kp 15, Ki 3, Kd 3), 10 ms
"""
from dataclasses import dataclass

import numpy as np


def _clamp(x, lo, hi):
    """스칼라 범위 제한 (np.clip 보다 약 20배 빠름 — 1 ms 루프에서 매 틱 여러 번 부름)."""
    return lo if x < lo else hi if x > hi else float(x)


@dataclass
class Limits:
    lo: float = -np.inf
    hi: float = np.inf

    def clip(self, x):
        return _clamp(x, self.lo, self.hi)


class PID:
    """미분은 측정값에만 적용(설정값이 바뀌어도 튀지 않음), 출력 포화 시 적분 정지(anti-windup).

    u = ff + Kp·e + Ki·∫e dt − Kd·d(y)/dt
    """

    def __init__(self, kp, ki, kd, dt_s, limits: Limits = Limits()):
        self.kp, self.ki, self.kd, self.dt_s = kp, ki, kd, dt_s
        self.limits = limits
        self.reset()

    def reset(self):
        self.integral = 0.0
        self.prev_y = None

    def update(self, setpoint, measured, ff=0.0):
        e = setpoint - measured
        dy = 0.0 if self.prev_y is None else (measured - self.prev_y) / self.dt_s
        self.prev_y = measured
        u_unsat = ff + self.kp * e + self.ki * self.integral - self.kd * dy
        u = self.limits.clip(u_unsat)
        if u == u_unsat or (u_unsat > u and e < 0) or (u_unsat < u and e > 0):
            self.integral += e * self.dt_s
        return u


class IPController:
    """I-P 제어기: 적분은 오차에, 비례는 측정값에만.

    u = Ki·∫(r − y) dt − Kp·y
    설정값을 계단으로 바꿔도 비례항이 튀지 않아 오버슈트가 작다.
    """

    def __init__(self, kp, ki, dt_s, limits: Limits = Limits()):
        self.kp, self.ki, self.dt_s = kp, ki, dt_s
        self.limits = limits
        self.reset()

    def reset(self, measured=0.0):
        # 현재 측정값에서 출력이 0 이 되도록 적분 초기화 (범프리스 시작)
        self.integral = self.kp * measured / self.ki if self.ki else 0.0

    def update(self, setpoint, measured):
        e = setpoint - measured
        u_unsat = self.ki * self.integral - self.kp * measured
        u = self.limits.clip(u_unsat)
        if u == u_unsat or (u_unsat > u and e < 0) or (u_unsat < u and e > 0):
            self.integral += e * self.dt_s
        return u


class PIController(PID):
    """초기안 비교용 PI (Kd = 0)."""

    def __init__(self, kp, ki, dt_s, limits: Limits = Limits()):
        super().__init__(kp, ki, 0.0, dt_s, limits)


class HeadThermalFeedforward:
    """2-노드 열모델을 역산한 피드포워드 전력 [W].

    목표 온도 궤적 T_ref(t) 를 따라가는 데 필요한 전력
        P_ff = C_total · dT_ref/dt + (MACOR 손실 + 복사 손실)(T_ref)
    """

    def __init__(self, c_total_j_k=15.0, g_macor_w_k=0.088, emissivity=0.5,
                 rad_area_m2=1.25e-3, t_amb_c=25.0):
        self.c = c_total_j_k
        self.g = g_macor_w_k
        self.eps_a = emissivity * rad_area_m2
        self.t_amb_c = t_amb_c

    def power_w(self, t_ref_c, dt_ref_c_s):
        tk, ta = t_ref_c + 273.15, self.t_amb_c + 273.15
        q_loss = self.g * (t_ref_c - self.t_amb_c) + self.eps_a * 5.670e-8 * (tk ** 4 - ta ** 4)
        return self.c * dt_ref_c_s + q_loss
