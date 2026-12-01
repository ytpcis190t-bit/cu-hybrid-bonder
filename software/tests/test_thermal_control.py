"""열 모델 · 하중 루프 · 온도 루프 시험.

중간고사 18·24쪽 결과와 KPI 를 기준으로 확인한다.
실행: 저장소 최상위 폴더에서  python -m pytest software/tests -v
"""
import pytest

from simulation.digital_twin.scenarios import (run_cooldown, run_force_step,
                                               run_open_loop_heatup, run_temperature_profile)
from simulation.digital_twin.thermal import HeadThermal
from software.control.loops import LEGACY_FORCE_LOOP, LEGACY_TEMP_LOOP


# ── 열 모델 (중간고사 18쪽) ─────────────────────────────────
def test_heatup_400c_within_kpi():
    """1 kW 로 400 °C 까지: 중간고사 6.5 s, KPI 는 그 이내."""
    t = run_open_loop_heatup(400.0)
    assert 5.0 < t <= 6.5


def test_losses_at_400c():
    """400 °C 에서 MACOR 33 W + 복사 7 W."""
    h = HeadThermal(t0_c=400.0)
    h.t_heater_c = 400.0
    q_macor, q_rad, _ = h.losses_w()
    assert q_macor == pytest.approx(33.0, abs=0.5)
    assert q_rad == pytest.approx(7.0, abs=0.5)


def test_cooldown_400_to_100c():
    """N₂ 냉각 ON: 중간고사 약 30 s."""
    assert 25.0 < run_cooldown(400.0, 100.0) < 40.0


# ── 하중 루프 (중간고사 24쪽) ───────────────────────────────
def test_force_step_meets_kpi():
    """1 ms I-P, 지연 5 ms, 44 N 계단: 오버슈트 < 0.5 N, 유지 ±0.37 N 이내."""
    r = run_force_step(44.0, delay_s=0.005)
    assert r.overshoot() < 0.5
    assert r.hold_band(after_s=0.5) < 0.37


@pytest.mark.parametrize("delay_ms", [2, 5, 8, 12])
def test_force_loop_stable_up_to_12ms(delay_ms):
    r = run_force_step(44.0, duration_s=2.0, delay_s=delay_ms / 1000)
    assert not r.diverged(limit=5.0)
    assert r.overshoot() < 4.0


def test_force_loop_unstable_beyond_margin():
    """지연 여유 확인: 15 ms 에서는 발산 (중간고사는 13 ms 에서 불안정)."""
    r = run_force_step(44.0, duration_s=2.0, delay_s=0.015)
    assert r.diverged(limit=5.0)


def test_legacy_10ms_pi_diverges():
    """중간고사 초기안 (10 ms PI, Kp 8×10⁻⁵, 지연 5 ms) 은 발산 — 트러블슈팅 근거."""
    r = run_force_step(44.0, duration_s=2.0, delay_s=0.005, loop_cfg=LEGACY_FORCE_LOOP)
    assert r.diverged(limit=5.0)


def test_force_holds_during_thermal_expansion():
    """툴이 25 → 250 °C 로 가열되며 적층이 늘어나도 (외란) 하중을 유지한다."""
    r = run_force_step(44.0, duration_s=6.0, tool_heating=(25.0, 250.0, 4.0))
    assert r.hold_band(after_s=0.5) < 0.5


# ── 온도 루프 ───────────────────────────────────────────────
def test_temperature_loop_meets_kpi():
    """피드포워드 + PID: 오버슈트 < 3 °C (중간고사 2.8 °C), 유지 ±0.5 °C."""
    r = run_temperature_profile(250.0, duration_s=40.0)
    assert r.overshoot() < 3.0
    assert r.hold_band(after_s=20.0) < 0.5


def test_temperature_loop_improved_over_legacy():
    """궤적 감속 + 지연 보정(2자유도) 적용 전후 비교 — 고도화 근거."""
    new = run_temperature_profile(250.0, duration_s=25.0)
    old = run_temperature_profile(250.0, duration_s=25.0, loop_cfg=LEGACY_TEMP_LOOP)
    assert new.overshoot() < old.overshoot() / 2
