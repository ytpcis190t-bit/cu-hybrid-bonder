"""HMI 실행:  python -m software.hmi.main   (저장소 최상위 폴더에서)

옵션
    --backend stub|sil   장비 선택. sil 은 고민수의 SilBackend 가 완성된 뒤 사용
    --seed N             난수 시드 (같은 값이면 같은 결과)
    --log-dir DIR        공정 로그 CSV 폴더 (기본 logs)
    --screenshot PATH    화면 없이 데모를 돌려 창을 PNG 로 저장하고 종료 (보고서·확인용)
"""
import argparse
import sys
import time

from software.control.aligner import SimAligner
from software.control.logger import ProcessLogger
from software.control.recipe import Cmd, Recipe
from software.control.runtime import ProcessRuntime
from software.control.sequencer import ProcessSequencer, Step


RQ_SWEEP = (1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0)
TIME_SWEEP = (5, 10, 15, 20, 30, 45, 60)


def yield_with_sensitivity(recipe, n_wafers=100, n_sweep=30):
    """레시피 수율 + 수율 탭용 민감도 곡선 (Rq, 본딩 시간을 바꿔 가며, 나머지는 레시피 그대로)."""
    from software.yield_sim import predict
    res = predict(recipe, n_wafers=n_wafers)
    base = res["inputs"]
    res["sweep_rq"] = (list(RQ_SWEEP),
                       [predict({**base, "rq_nm": v}, n_wafers=n_sweep)["yield"] for v in RQ_SWEEP])
    res["sweep_time"] = (list(TIME_SWEEP),
                         [predict({**base, "bond_time_min": v}, n_wafers=n_sweep)["yield"]
                          for v in TIME_SWEEP])
    return res


def build_runtime(backend="stub", seed=0, log_dir="logs"):
    if backend == "sil":
        from software.firmware_sil.backend import SilBackend
        be, name = SilBackend(seed=seed), "SIL 펌웨어 (SilBackend)"
    else:
        from software.control.stub_backend import StubBackend
        be, name = StubBackend(seed=seed), "임시 대역 (StubBackend)"
    seq = ProcessSequencer(Recipe(), aligner=SimAligner(seed=seed),
                           yield_fn=yield_with_sensitivity,
                           logger=ProcessLogger(folder=log_dir))
    return ProcessRuntime(be, seq), name


def _pick_font(app):
    from PySide6.QtGui import QFont, QFontDatabase
    fams = set(QFontDatabase.families())
    for f in ("Malgun Gothic", "맑은 고딕", "Apple SD Gothic Neo", "Noto Sans CJK KR", "NanumGothic"):
        if f in fams:
            app.setFont(QFont(f, 9))
            return f
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description="Cu–Cu 하이브리드 TC 본더 HMI")
    ap.add_argument("--backend", choices=["stub", "sil"], default="stub")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--log-dir", default="logs")
    ap.add_argument("--screenshot", default=None)
    args = ap.parse_args(argv)

    from PySide6.QtWidgets import QApplication

    from .controller import SimController
    from .main_window import MainWindow

    app = QApplication.instance() or QApplication(sys.argv)
    _pick_font(app)
    rt, name = build_runtime(args.backend, args.seed, args.log_dir)
    ctl = SimController(rt)
    win = MainWindow(ctl, name)

    if args.screenshot:
        capture_demo(app, win, ctl, args.screenshot)
        win.close()
        win.deleteLater()
        app.processEvents()
        return 0

    win.show()
    ctl.start_thread()
    return app.exec()


def capture_demo(app, win, ctl, path, fault=None, preset=0):
    """창을 띄우지 않고 레시피 프리셋으로 공정을 돌린 뒤 화면을 저장한다 (fault: 본딩 중 주입할 고장)."""
    win.resize(1600, 960)
    win.recipe.preset.setCurrentIndex(preset)
    win.on_start()
    ctl.submit(Cmd.SET_SIM_SPEED, 60)
    t0 = time.time()
    while ctl.rt.seq.step not in (Step.DONE, Step.FAULT) and time.time() - t0 < 120:
        ctl.advance(0.05)
        if fault and ctl.rt.seq.step == Step.BOND and ctl.rt.seq.hold_t:
            ctl.submit(Cmd.INJECT_FAULT, fault)
            fault = None
            for _ in range(20):
                ctl.advance(0.05)
            break
    win.refresh()
    win.refresh()
    app.processEvents()
    win.grab().save(path)
    return ctl.rt.seq.step


if __name__ == "__main__":
    sys.exit(main())
