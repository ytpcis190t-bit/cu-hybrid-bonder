"""수율 모듈 외부 API — 인터페이스 규약 v0.1, 10장.

    predict(recipe, n_wafers=200) -> dict

시퀀서가 UNLOAD 단계에서 호출하고, HMI 수율 탭이 결과를 그린다.
"""
import numpy as np

from .wafer import WaferConfig, die_centers, monte_carlo_yield, simulate_wafer

# 레시피에서 읽는 필드 (인터페이스 규약 4.1) 와 기본값
RECIPE_DEFAULTS = {
    "bond_temp_c": 250.0,
    "bond_time_min": 30.0,
    "rq_nm": 2.5,
    "f111": 0.97,
    "delta_t_tool_chuck_k": 0.0,
}

MAP_SEED = 62  # 대표 웨이퍼 맵용 시드 (중간고사 maps.py 와 같음)


def _read_recipe(recipe):
    """dict 또는 속성을 가진 객체(Recipe dataclass)에서 필요한 값만 꺼낸다."""
    out = {}
    for key, default in RECIPE_DEFAULTS.items():
        if isinstance(recipe, dict):
            val = recipe.get(key, default)
        else:
            val = getattr(recipe, key, default)
        out[key] = float(val)
    return out


def interface_temp_c(bond_temp_c, delta_t_tool_chuck_k):
    """툴–척 온도차가 있을 때의 접합 계면 온도.

    가정: 척 설정값만 ΔT 만큼 낮추므로(규약 6장), 얇은 시편 계면은 툴과 척의 평균 온도.
    """
    return bond_temp_c - delta_t_tool_chuck_k / 2


def predict(recipe, n_wafers=200, cfg: WaferConfig = WaferConfig(), seed0=0):
    """레시피로 수율을 예측한다.

    반환 dict
        yield            : 평균 수율 0–1
        yield_ci95       : (하한, 상한) 0–1
        area_ratio_mean  : 공칭 조건의 접합 면적률 0–1 (산포 없음)
        interface_temp_c : 계산에 쓴 계면 온도
        die_xy_mm        : 다이 중심 좌표 (N, 2)
        area_ratio_map   : 대표 웨이퍼의 다이별 면적률 (N,)
        pass_map         : 대표 웨이퍼의 다이별 판정 (N,) 문자열
                           "pass" / "fail_area" (면적 부족) / "fail_particle" (입자 결함)
        map_yield        : 대표 웨이퍼 1장의 수율
        inputs           : 계산에 쓴 레시피 값
    """
    r = _read_recipe(recipe)
    temp = interface_temp_c(r["bond_temp_c"], r["delta_t_tool_chuck_k"])
    args = (r["rq_nm"], r["f111"], temp, r["bond_time_min"])

    mean, lo, hi = monte_carlo_yield(*args, n_wafers=n_wafers, seed0=seed0, cfg=cfg)

    dies = die_centers(cfg)
    area, passed, particle_ok = simulate_wafer(*args, seed=MAP_SEED, cfg=cfg, dies=dies)
    pass_map = np.where(passed, "pass",
                        np.where(area < cfg.area_threshold, "fail_area", "fail_particle"))

    from .model import area_ratio
    return {
        "yield": mean,
        "yield_ci95": (lo, hi),
        "area_ratio_mean": float(area_ratio(*args)),
        "interface_temp_c": temp,
        "die_xy_mm": dies,
        "area_ratio_map": area,
        "pass_map": pass_map,
        "map_yield": float(passed.mean()),
        "inputs": r,
    }
