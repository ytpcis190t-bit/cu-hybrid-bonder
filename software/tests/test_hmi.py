"""HMI 시험 — 작업 9·10번. 화면 없이(offscreen) 창을 만들고 버튼으로 공정을 돌린다.

PySide6 가 없으면 건너뛴다.
"""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("pyqtgraph")

from PySide6.QtWidgets import QApplication  # noqa: E402

from software.control.aligner import PerfectAligner  # noqa: E402
from software.control.recipe import Cmd, Recipe  # noqa: E402
from software.control.runtime import ProcessRuntime  # noqa: E402
from software.control.sequencer import ProcessSequencer, Step  # noqa: E402
from software.firmware_sil.backend import SilBackend  # noqa: E402
from software.hmi.controller import SimController  # noqa: E402
from software.hmi.main_window import MainWindow  # noqa: E402

QUICK = {"bond_time_min": 1.0, "reduce_time_s": 20, "purge_time_s": 3}


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def make(app):
    seq = ProcessSequencer(Recipe(), aligner=PerfectAligner())
    ctl = SimController(ProcessRuntime(SilBackend(seed=0), seq))
    win = MainWindow(ctl)
    win.timer.stop()                      # 테스트에서는 refresh 를 직접 부른다
    return ctl, win


def run_until(ctl, win, steps, max_iter=4000, budget_frac=0.85):
    for _ in range(max_iter):
        ctl.advance(0.05, budget_frac=budget_frac)
        if ctl.rt.seq.step in steps:
            break
    win.refresh()
    return ctl.rt.seq.step


def set_quick(win):
    win.recipe.preset.setCurrentIndex(win.recipe.preset.count() - 1)   # 빠른 시험 프리셋
    for k, v in QUICK.items():
        assert win.recipe.boxes[k].value() == pytest.approx(v)


def test_window_builds_and_idle_state(app):
    ctl, win = make(app)
    win.refresh()
    assert win.step_label.text() == "대기"
    assert win.btn_start.isEnabled() and not win.btn_stop.isEnabled()
    assert not win.btn_reset.isEnabled()


def test_start_button_runs_process_to_done(app):
    ctl, win = make(app)
    set_quick(win)
    win.on_start()
    ctl.submit(Cmd.SET_SIM_SPEED, 60)
    ctl.advance(0.05)
    win.refresh()
    assert not win.btn_start.isEnabled() and win.btn_stop.isEnabled()
    assert not win.recipe.boxes["bond_temp_c"].isEnabled()      # 운전 중 레시피 잠금
    assert run_until(ctl, win, {Step.DONE, Step.FAULT}) == Step.DONE
    assert win.step_label.text() == "완료"
    assert len(ctl.hist["t"]) > 100
    assert ctl.rt.seq.recipe.bond_time_min == 1.0               # 화면 레시피가 적용됐는지


def test_fault_button_and_reset_flow(app):
    ctl, win = make(app)
    set_quick(win)
    win.on_start()
    ctl.submit(Cmd.SET_SIM_SPEED, 60)
    run_until(ctl, win, {Step.BOND})
    ctl.submit(Cmd.INJECT_FAULT, "door_open")
    ctl.advance(0.05)
    win.refresh()
    assert win.step_label.text() == "FAULT"
    assert win.alarm_table.rowCount() >= 1
    assert win.alarm_table.item(0, 0).text() == "A002"
    assert "SR1 정지군 차단" in win.il.relay.text() and "STO" in win.il.relay.text()
    assert win.btn_reset.isEnabled()
    ctl.submit(Cmd.ACK_ALARM)
    ctl.submit(Cmd.CLEAR_FAULTS)                                # 도어 닫음
    ctl.advance(0.05)
    ctl.submit(Cmd.RESET)
    ctl.advance(0.05)
    win.refresh()
    assert ctl.rt.seq.step == Step.IDLE
    assert "SR1 정지군 정상" in win.il.relay.text()


def test_invalid_recipe_shows_rejection(app):
    ctl, win = make(app)
    ctl.submit(Cmd.LOAD_RECIPE, {"bond_force_n": 5.0, "tack_force_n": 8.0})  # 가접합 ≥ 본딩
    ctl.advance(0.05)
    win.refresh()
    assert "거부" in win.result_label.text()


def test_speed_selector_changes_sim_speed(app):
    ctl, win = make(app)
    win.speed.setCurrentIndex(1)
    ctl.advance(0.05)
    assert ctl.rt.seq.sim_speed == 10


def test_fast_forward_only_in_steady_hold(app):
    """60× 에서 정상상태 유지 구간만 빨리감기하고, 표준 30 min 레시피도 수율이 정상으로 나온다."""
    ctl, win = make(app)
    win.on_start()                                              # 표준 프리셋
    ctl.submit(Cmd.SET_SIM_SPEED, 60)
    run_until(ctl, win, {Step.DONE, Step.FAULT}, max_iter=20000, budget_frac=0.05)
    seq = ctl.rt.seq
    assert seq.step == Step.DONE
    assert ctl.skipped_total_s > 1000                           # 30 min 중 대부분을 빨리감기
    events = [r["event"] for r in seq.logger.rows]
    assert any("빨리감기 합계" in e and "BOND" in e for e in events)
    assert not any("빨리감기" in e and ("TACK" in e or "PUMPDOWN" in e) for e in events)


# ── 11·12번: 비전 정렬 탭, 수율 예측 탭 ─────────────────────
def make_full(app):
    from software.control.aligner import SimAligner
    from software.hmi.main import yield_with_sensitivity
    seq = ProcessSequencer(Recipe(), aligner=SimAligner(seed=1),
                           yield_fn=lambda r: yield_with_sensitivity(r, n_wafers=30, n_sweep=10))
    ctl = SimController(ProcessRuntime(SilBackend(seed=0), seq))
    win = MainWindow(ctl)
    win.timer.stop()
    return ctl, win


def test_vision_tab_shows_images_and_history(app):
    ctl, win = make_full(app)
    set_quick(win)
    win.on_start()
    ctl.submit(Cmd.SET_SIM_SPEED, 60)
    run_until(ctl, win, {Step.TACK, Step.FAULT})
    hist = ctl.rt.seq.aligner.history
    assert len(hist) >= 1 and hist[-1]["ok"]
    assert win.vision.table.rowCount() == len(hist)
    view = win.vision.views[("top", 0)]
    assert view.img.image is not None and view.img.image.shape == (160, 160)
    assert len(view.cross.xData) == 4                        # 검출 십자선
    assert "캘리브레이션" in win.vision.info.text()


def test_yield_tab_shows_map_and_sweeps(app):
    ctl, win = make_full(app)
    set_quick(win)
    win.on_start()
    ctl.submit(Cmd.SET_SIM_SPEED, 60)
    assert run_until(ctl, win, {Step.DONE, Step.FAULT}) == Step.DONE
    yt = win.yield_tab
    assert "예측 수율" in yt.headline.text()
    assert len(yt.dies.data) == 137
    x, y = yt.l_rq.getData()
    assert len(x) == 8 and y[0] >= y[-1]                     # Rq 가 커질수록 수율 감소
    yt.mode.setCurrentIndex(1)                               # 면적률 지도로 전환
    assert len(yt.dies.data) == 137


def test_new_start_resets_alignment_and_yield(app):
    ctl, win = make_full(app)
    set_quick(win)
    win.on_start()
    ctl.submit(Cmd.SET_SIM_SPEED, 60)
    run_until(ctl, win, {Step.DONE})
    win.on_start()
    ctl.advance(0.05)
    win.refresh()
    assert ctl.rt.seq.aligner.history == []
    assert ctl.rt.seq.yield_result is None
    assert yt_empty(win)


def yt_empty(win):
    return len(win.yield_tab.dies.data) == 0
