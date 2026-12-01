"""150 mm 웨이퍼 다이 배치와 Monte Carlo 수율 계산.

중간고사 midterm/yield_simulation_code/yieldsim.py 를 모듈화한 것.
난수 순서와 시드 규칙을 그대로 지켜서, 같은 입력이면 중간고사와 같은 숫자가 나온다.
"""
from dataclasses import dataclass, field

import numpy as np

from .model import area_ratio


@dataclass(frozen=True)
class WaferConfig:
    """웨이퍼·공정 산포 설정 (기본값 = 중간고사 설정)."""
    wafer_mm: float = 150.0      # 웨이퍼 지름
    edge_excl_mm: float = 3.0    # 가장자리 제외 폭
    die_mm: float = 10.0         # 다이 한 변
    area_threshold: float = 0.80 # 합격 기준 접합 면적률
    d0_per_cm2: float = 0.05     # 입자 결함 밀도 [개/cm²]
    rq_cv: float = 0.15          # 다이별 Rq 산포 (변동계수, 로그정규)
    temp_sigma_c: float = 1.0    # 다이별 온도 산포 [°C]
    edge_temp_drop_c: float = 5.0  # 중심 대비 가장자리 온도 저하 [°C]
    f111_sigma: float = 0.02     # 다이별 (111) 비율 산포

    @property
    def usable_radius_mm(self):
        return self.wafer_mm / 2 - self.edge_excl_mm

    @property
    def die_area_cm2(self):
        return (self.die_mm / 10) ** 2


def die_centers(cfg: WaferConfig = WaferConfig()):
    """유효 영역 안에 네 모서리가 모두 들어가는 다이의 중심 좌표 (N, 2) [mm]."""
    w, d, r = cfg.wafer_mm, cfg.die_mm, cfg.usable_radius_mm
    xs = np.arange(-w / 2, w / 2, d)
    centers = [
        (x + d / 2, y + d / 2)
        for x in xs for y in xs
        if all(np.hypot(x + dx, y + dy) <= r for dx in (0, d) for dy in (0, d))
    ]
    return np.array(centers)


def simulate_wafer(rq_nm, f111, temp_c, time_min, seed=None,
                   cfg: WaferConfig = WaferConfig(), dies=None):
    """웨이퍼 1장을 시뮬레이션한다.

    반환: (area, passed, particle_ok)
        area        : 다이별 접합 면적률 (N,)
        passed      : 다이별 합격 여부 (N,) bool
        particle_ok : 다이별 입자 결함 없음 여부 (N,) bool
    """
    if dies is None:
        dies = die_centers(cfg)
    n = len(dies)
    g = np.random.default_rng(seed)
    rho = np.hypot(dies[:, 0], dies[:, 1]) / cfg.usable_radius_mm

    # 난수 뽑는 순서를 바꾸지 말 것 (중간고사 결과 재현용)
    s = np.sqrt(np.log(1 + cfg.rq_cv ** 2))
    rq_d = rq_nm * np.exp(g.normal(-s * s / 2, s, n))
    temp_d = temp_c - cfg.edge_temp_drop_c * rho ** 2 + g.normal(0, cfg.temp_sigma_c, n)
    f111_d = np.clip(g.normal(f111, cfg.f111_sigma, n), 0, 1)

    area = area_ratio(rq_d, f111_d, temp_d, time_min)
    particle_ok = g.random(n) < np.exp(-cfg.d0_per_cm2 * cfg.die_area_cm2)
    passed = (area >= cfg.area_threshold) & particle_ok
    return area, passed, particle_ok


def monte_carlo_yield(rq_nm, f111, temp_c, time_min, n_wafers=200,
                      seed0=0, cfg: WaferConfig = WaferConfig()):
    """웨이퍼 n_wafers 장의 평균 수율과 95 % 구간.

    반환: (평균, 2.5 백분위, 97.5 백분위), 모두 0–1
    시드는 seed0, seed0+1, ... 을 쓴다 (중간고사는 seed0=0).
    """
    dies = die_centers(cfg)
    ys = [
        simulate_wafer(rq_nm, f111, temp_c, time_min, seed=seed0 + i, cfg=cfg, dies=dies)[1].mean()
        for i in range(n_wafers)
    ]
    return float(np.mean(ys)), float(np.percentile(ys, 2.5)), float(np.percentile(ys, 97.5))
