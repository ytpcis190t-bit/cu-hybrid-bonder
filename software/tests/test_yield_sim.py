"""수율 모듈 회귀 테스트.

모듈화 후에도 중간고사 결과(midterm/yield_simulation_code/res.json)와 같은 숫자가 나오는지 확인한다.
실행: 저장소 최상위 폴더에서  python -m pytest software/tests -v
"""
import json
from pathlib import Path

import numpy as np
import pytest

from software.yield_sim import (WaferConfig, area_ratio, die_centers,
                                interface_temp_c, monte_carlo_yield, predict)

RES = json.loads((Path(__file__).resolve().parents[2]
                  / "midterm" / "yield_simulation_code" / "res.json").read_text(encoding="utf-8"))


def test_die_count():
    assert len(die_centers()) == 137


@pytest.mark.parametrize("i", range(11))
def test_area_ratio_matches_midterm(i):
    rq = RES["Rq"][i]
    assert area_ratio(rq, 0.97, 250, 30) * 100 == pytest.approx(RES["A_Rq_30"][i], rel=1e-9)


@pytest.mark.parametrize("i", [3, 4, 5, 6])  # 수율이 급변하는 Rq 2.0–4.0 nm 구간
def test_yield_vs_rq_matches_midterm(i):
    rq = RES["Rq"][i]
    y = monte_carlo_yield(rq, 0.97, 250, 30, n_wafers=100)[0]
    assert y * 100 == pytest.approx(RES["Y_Rq_30"][i], abs=1e-9)


@pytest.mark.parametrize("key", ["A", "D", "E"])
def test_scenarios_match_midterm(key):
    rq, f = {"A": (11.6, 0.26), "D": (3.2, 0.97), "E": (1.4, 0.97)}[key]
    got = monte_carlo_yield(rq, f, 250, 30, n_wafers=200)
    assert got == pytest.approx(tuple(RES["sc"][key]["30"]), abs=1e-12)


def test_predict_default_recipe():
    r = predict({}, n_wafers=50)
    assert 0.85 < r["yield"] < 0.97          # Rq 2.5 nm, 250 °C, 30 min → 약 93 %
    assert r["pass_map"].shape == (137,)
    assert set(np.unique(r["pass_map"])) <= {"pass", "fail_area", "fail_particle"}
    assert r["yield_ci95"][0] <= r["yield"] <= r["yield_ci95"][1]


def test_predict_accepts_object():
    class Recipe:
        bond_temp_c = 250
        bond_time_min = 30
        rq_nm = 3.2
        f111 = 0.97
    assert predict(Recipe(), n_wafers=20)["inputs"]["rq_nm"] == 3.2


def test_rough_surface_drops_yield():
    """데모 불량 유도 1: Rq 4.0 nm → 수율 급락."""
    good = predict({"rq_nm": 2.5}, n_wafers=50)["yield"]
    bad = predict({"rq_nm": 4.0}, n_wafers=50)["yield"]
    assert bad < good - 0.5


def test_delta_t_lowers_interface_temp_and_yield():
    """데모 불량 유도 2: 툴–척 ΔT 20 K → 계면 온도 10 °C 저하 → 수율 저하."""
    assert interface_temp_c(250, 20) == 240
    good = predict({"rq_nm": 3.2}, n_wafers=50)["yield"]
    bad = predict({"rq_nm": 3.2, "delta_t_tool_chuck_k": 20}, n_wafers=50)["yield"]
    assert bad < good


def test_config_is_adjustable():
    strict = WaferConfig(area_threshold=0.95)
    assert monte_carlo_yield(2.5, 0.97, 250, 30, n_wafers=20, cfg=strict)[0] < \
        monte_carlo_yield(2.5, 0.97, 250, 30, n_wafers=20)[0]
