"""Z축 서보 + 접촉 강성 + 로드셀 모델.

근거: 중간고사 24쪽과 발표 노트
    접촉 강성 2 MN/m · 서보 속도 루프 1차 지연 5 ms · 통신(수송) 지연 2–12 ms
    로드셀 24-bit 4 kSPS, 잡음 0.03 N · 적층 열팽창 외란 35 µm (FEA, 400 °C 기준)

좌표: z 는 상한 원점에서 아래쪽(+)으로 잰 헤드 위치 [m]. 인터페이스 규약의 z_mm 와 같은 방향.
"""
from collections import deque
from dataclasses import dataclass

import numpy as np


def _clamp(x, lo, hi):
    """스칼라 범위 제한 (np.clip 보다 약 20배 빠름 — 1 ms 루프에서 매 틱 여러 번 부름)."""
    return lo if x < lo else hi if x > hi else float(x)


@dataclass
class ForceAxisParams:
    k_contact_n_m: float = 2.0e6     # 접촉 강성
    servo_tau_s: float = 0.005       # 서보 속도 루프 1차 지연
    transport_delay_s: float = 0.005 # 통신 지연 (2–12 ms 범위에서 바꿔 가며 시험)
    v_max_m_s: float = 0.02          # 속도 명령 한계 [가정: 볼스크루 Ø12, 200 W 서보]
    z_contact_m: float = 0.060       # 툴이 시편에 닿는 위치 [가정]
    z_max_m: float = 0.065           # Z 스트로크 65 mm
    thermal_exp_m: float = 35e-6     # 400 °C 에서 적층 열팽창 (FEA)
    thermal_ref_dt_k: float = 375.0  # 위 값의 기준 온도차 (400 − 25)
    loadcell_noise_n: float = 0.03
    loadcell_fs_n: float = 100.0


class ForceAxis:
    """step(dt, v_cmd, t_tool_c) → 실제 하중 [N]."""

    def __init__(self, p: ForceAxisParams = ForceAxisParams(), z0_m=None, dt_s=0.001, rng=None):
        self.p = p
        self.dt_s = dt_s
        self.z_m = p.z_contact_m if z0_m is None else z0_m
        self.v_m_s = 0.0
        n_delay = max(0, int(round(p.transport_delay_s / dt_s)))
        self._cmd_buf = deque([0.0] * n_delay, maxlen=n_delay) if n_delay else None
        self.rng = rng if rng is not None else np.random.default_rng()
        self.force_n = 0.0

    def thermal_expansion_m(self, t_tool_c, t_amb_c=25.0):
        """헤드 적층의 열팽창: 온도차에 비례한다고 가정."""
        return self.p.thermal_exp_m * (t_tool_c - t_amb_c) / self.p.thermal_ref_dt_k

    def step(self, v_cmd_m_s, t_tool_c=25.0):
        p, dt = self.p, self.dt_s
        v_cmd = _clamp(v_cmd_m_s, -p.v_max_m_s, p.v_max_m_s)
        if self._cmd_buf is not None:
            delayed = self._cmd_buf[0]
            self._cmd_buf.append(v_cmd)
        else:
            delayed = v_cmd
        self.v_m_s += dt / p.servo_tau_s * (delayed - self.v_m_s)
        self.z_m = _clamp(self.z_m + self.v_m_s * dt, 0.0, p.z_max_m)
        penetration = self.z_m - p.z_contact_m + self.thermal_expansion_m(t_tool_c)
        self.force_n = p.k_contact_n_m * max(0.0, penetration)
        return self.force_n

    def read_loadcell(self):
        f = self.force_n + self.rng.normal(0.0, self.p.loadcell_noise_n)
        return _clamp(f, -self.p.loadcell_fs_n, self.p.loadcell_fs_n)
