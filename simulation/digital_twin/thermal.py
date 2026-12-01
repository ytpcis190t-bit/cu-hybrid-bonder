"""본딩 헤드 2-노드 집중 열모델 + 척 1-노드 열모델 + 열전대 모델.

근거: 중간고사 18쪽 (팀 2-노드 집중 열모델) 과 발표 노트
    AlN 히터 9 J/K · WC 툴+다이 6 J/K · MACOR 단열 0.088 W/K · 복사 ε 0.5
    히터 1 kW (48 V DC PWM) · N₂ 냉각 채널 0.6 W/K
    목표 결과: 1 kW 로 400 °C 까지 약 6.5 s, 400 → 100 °C 약 30 s, 400 °C 손실 33 W + 복사 7 W

열 흐름
    히터 전력 P ──▶ [노드 1: AlN 히터] ──G_c──▶ [노드 2: WC 툴+다이] ──▶ 복사, N₂ 냉각
                         │
                         └── MACOR 단열 G_m ──▶ 수랭 헤드 (주변 온도)
"""
from dataclasses import dataclass

import numpy as np


def _clamp(x, lo, hi):
    """스칼라 범위 제한 (np.clip 보다 약 20배 빠름 — 1 ms 루프에서 매 틱 여러 번 부름)."""
    return lo if x < lo else hi if x > hi else float(x)

SIGMA_SB = 5.670e-8  # 슈테판–볼츠만 상수 [W/m²K⁴]


@dataclass
class HeadThermalParams:
    c_heater_j_k: float = 9.0       # AlN 히터 열용량
    c_tool_j_k: float = 6.0         # WC 툴 + 다이 열용량
    g_macor_w_k: float = 0.088      # MACOR t15 단열 (히터 → 수랭 헤드)
    g_contact_w_k: float = 20.0     # 히터–툴 접촉 열전도 [가정: 6.5 s 승온에 맞춘 값, 시제품 측정으로 확인]
    emissivity: float = 0.5         # 툴 표면 복사율
    rad_area_m2: float = 1.25e-3    # 복사 면적 [가정: 400 °C 복사 7 W 에 맞춘 값]
    g_n2_w_k: float = 0.6           # N₂ 냉각 채널 ON 일 때
    p_max_w: float = 1000.0         # 히터 최대 전력
    t_amb_c: float = 25.0           # 주변·수랭 온도


@dataclass
class ChuckThermalParams:
    """척(하부 스테이지) 1-노드 모델. 중간고사 자료에 값이 없어 전부 가정값."""
    c_j_k: float = 400.0            # 척 열용량 [가정]
    g_loss_w_k: float = 1.2         # 척 → 주변 손실 [가정]
    p_max_w: float = 600.0          # 시스 히터 최대 전력 [가정]
    t_amb_c: float = 25.0


class HeadThermal:
    """본딩 헤드 열모델. step() 한 번이 dt_s 만큼 진행한다."""

    def __init__(self, p: HeadThermalParams = HeadThermalParams(), t0_c=None):
        self.p = p
        t0 = p.t_amb_c if t0_c is None else t0_c
        self.t_heater_c = t0
        self.t_tool_c = t0

    def losses_w(self, n2_on=False):
        """현재 온도에서의 손실 (MACOR, 복사, N₂) [W]."""
        p = self.p
        q_macor = p.g_macor_w_k * (self.t_heater_c - p.t_amb_c)
        tk, ta = self.t_tool_c + 273.15, p.t_amb_c + 273.15
        q_rad = p.emissivity * SIGMA_SB * p.rad_area_m2 * (tk ** 4 - ta ** 4)
        q_n2 = p.g_n2_w_k * (self.t_tool_c - p.t_amb_c) if n2_on else 0.0
        return q_macor, q_rad, q_n2

    def step(self, dt_s, heater_duty, n2_on=False):
        p = self.p
        power = p.p_max_w * _clamp(heater_duty, 0.0, 1.0)
        q_macor, q_rad, q_n2 = self.losses_w(n2_on)
        q_c = p.g_contact_w_k * (self.t_heater_c - self.t_tool_c)
        self.t_heater_c += dt_s * (power - q_macor - q_c) / p.c_heater_j_k
        self.t_tool_c += dt_s * (q_c - q_rad - q_n2) / p.c_tool_j_k
        return self.t_tool_c


class ChuckThermal:
    def __init__(self, p: ChuckThermalParams = ChuckThermalParams(), t0_c=None):
        self.p = p
        self.t_c = p.t_amb_c if t0_c is None else t0_c

    def step(self, dt_s, heater_duty):
        p = self.p
        power = p.p_max_w * _clamp(heater_duty, 0.0, 1.0)
        self.t_c += dt_s * (power - p.g_loss_w_k * (self.t_c - p.t_amb_c)) / p.c_j_k
        return self.t_c


class Thermocouple:
    """1차 지연 + 잡음 열전대. 중간고사 24쪽: 지연 0.3 s."""

    def __init__(self, tau_s=0.3, noise_c=0.05, t0_c=25.0, rng=None):
        self.tau_s = tau_s
        self.noise_c = noise_c
        self.state_c = t0_c
        self.rng = rng if rng is not None else np.random.default_rng()

    def read(self, dt_s, true_c):
        self.state_c += dt_s / self.tau_s * (true_c - self.state_c)
        return self.state_c + self.rng.normal(0.0, self.noise_c)
