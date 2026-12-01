"""비전 정렬 시험 — 중간고사 21·22쪽 기준.

실행: 저장소 최상위 폴더에서  python -m pytest software/tests -v
"""
import numpy as np
import pytest

from software.vision import (AlignmentScene, OpticsParams, SimCamera, align, apply_affine,
                             detect_mark, flat_field, make_template, nominal_affine, render_mark)

P = OpticsParams()
T = make_template(P)


def test_ncc_subpixel_accuracy():
    """합성 영상 200장: 검출 오차 99.7 % 가 50 nm 이내 (중간고사 46 nm)."""
    rng = np.random.default_rng(0)
    errs = []
    for _ in range(200):
        c = np.array([80.0, 80.0]) + rng.uniform(-3, 3, 2)
        img = render_mark(c, rng.uniform(-0.5, 0.5), p=P, rng=rng)
        x, y, score = detect_mark(img, T)
        assert score > 0.9
        errs.append([x - c[0], y - c[1]])
    e_nm = np.hypot(*np.array(errs).T) * P.um_per_px * 1000
    assert np.percentile(e_nm, 99.7) < 50.0


def test_illumination_gradient_and_flat_field():
    """조명 기울기 6 % 는 수십 nm 치우침을 만들고, 플랫필드 보정으로 사라진다."""
    c = (80.0, 80.0)
    img = render_mark(c, illum_gradient=0.06, p=P, noise=False)
    flat = render_mark(c, illum_gradient=0.06, p=OpticsParams(mark_dn=P.background_dn), noise=False)
    bias_raw = abs(detect_mark(img, T)[0] - c[0]) * P.um_per_px * 1000
    bias_ff = abs(detect_mark(flat_field(img, flat), T)[0] - c[0]) * P.um_per_px * 1000
    assert bias_raw > 5.0
    assert bias_ff < 1.0


def test_missing_mark_is_reported():
    rng = np.random.default_rng(1)
    blank = (P.background_dn + rng.normal(0, P.read_noise_dn, (P.roi_px, P.roi_px))).astype(np.float32)
    x, _, score = detect_mark(blank, T)
    assert np.isnan(x) and score < 0.5


def test_affine_calibration():
    """5×5 캘리브레이션: 보정 전 최대 오차 수 µm → 보정 후 RMS < 0.1 µm (중간고사 50 nm)."""
    rng = np.random.default_rng(2)
    cam = SimCamera(rng=rng)
    A = cam.calibrate(T)
    v = rng.uniform(-500, 500, (60, 2))
    px = []
    for s in v:
        img, origin = cam.shoot(s)
        x, y, _ = detect_mark(img, T)
        px.append(np.array([x, y]) + origin)
    px = np.array(px)
    before = np.hypot(*(apply_affine(nominal_affine(P.um_per_px), px) - v).T)
    after = np.hypot(*(apply_affine(A, px) - v).T)
    assert before.max() > 2.0
    assert np.sqrt(np.mean(after ** 2)) < 0.1


@pytest.fixture(scope="module")
def scene_and_calib():
    scene = AlignmentScene(seed=3)
    return scene, scene.calibrate()


@pytest.mark.parametrize("dx,dy,dth", [(0.0, 0.0, 0.0), (2.0, -1.5, 0.01), (-0.4, 0.6, -0.005)])
def test_align_recovers_offset(scene_and_calib, dx, dy, dth):
    scene, cal = scene_and_calib
    tops, bottoms = scene.capture(dx, dy, dth)
    r = align(tops, bottoms, cal, scene.template)
    assert r["dx_um"] == pytest.approx(dx, abs=0.1)
    assert r["dy_um"] == pytest.approx(dy, abs=0.1)
    assert r["dtheta_deg"] == pytest.approx(dth, abs=0.001)


def test_align_ok_flag(scene_and_calib):
    scene, cal = scene_and_calib
    assert align(*scene.capture(0.3, 0.2, 0.0), cal, scene.template)["ok"]
    assert not align(*scene.capture(1.5, 0.0, 0.0), cal, scene.template)["ok"]
    assert not align(*scene.capture(0.0, 0.0, 0.03), cal, scene.template)["ok"]   # 끝단 1.7 µm
