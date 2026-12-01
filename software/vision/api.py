"""비전 모듈 외부 API — 인터페이스 규약 10장.

    align(images_top, images_bottom, calib, mark_sep_mm=6.5, tol_um=1.0) -> dict

상부(다이)·하부(기판) 시야에서 각각 마크 2개(L, R, 간격 6.5 mm)를 찾아
두 시편의 상대 위치 오차 Δx, Δy [µm] 와 회전 Δθ [°] 를 계산한다.
"""
import numpy as np

from .calib import apply_affine
from .detect import detect_mark


def _locate(item, template, A):
    """item 은 영상 또는 (ROI 영상, ROI 원점 [px]) 튜플."""
    img, origin = (item if isinstance(item, tuple) else (item, (0.0, 0.0)))
    x, y, score = detect_mark(img, template)
    if not np.isfinite(x):
        return None, score
    return apply_affine(A, (x + origin[0], y + origin[1]))[0], score


def align(images_top, images_bottom, calib, template, mark_sep_mm=6.5, tol_um=1.0):
    """
    images_top, images_bottom : [L 마크, R 마크]. 각 항목은 영상 또는 (ROI 영상, ROI 원점 [px]) 튜플
    calib    : {"top": 2×3 아핀, "bottom": 2×3 아핀} (픽셀 → 각 시야의 스테이지 좌표 [µm])
    template : detect.make_template() 결과

    반환 {dx_um, dy_um, dtheta_deg, ok, scores}
        dx, dy : 상부 마크 − 하부 마크 (L, R 평균) [µm]
        dtheta : 상부 − 하부 회전 [°]
        ok     : 마크를 모두 찾았고 |dx|, |dy| ≤ tol_um 이며 회전 오차로 인한 끝단 이동도 tol_um 이하
    """
    offsets, scores = [], []
    for img_t, img_b, A_t, A_b in zip(images_top, images_bottom,
                                      [calib["top"]] * 2, [calib["bottom"]] * 2):
        p_t, s_t = _locate(img_t, template, A_t)
        p_b, s_b = _locate(img_b, template, A_b)
        scores += [s_t, s_b]
        if p_t is None or p_b is None:
            return {"dx_um": np.nan, "dy_um": np.nan, "dtheta_deg": np.nan,
                    "ok": False, "scores": scores}
        offsets.append(p_t - p_b)
    off_l, off_r = offsets
    dx, dy = (off_l + off_r) / 2
    sep_um = mark_sep_mm * 1000
    dtheta_rad = np.arctan2(off_r[1] - off_l[1], sep_um)
    edge_um = abs(dtheta_rad) * sep_um / 2
    ok = bool(abs(dx) <= tol_um and abs(dy) <= tol_um and edge_um <= tol_um)
    return {"dx_um": float(dx), "dy_um": float(dy),
            "dtheta_deg": float(np.rad2deg(dtheta_rad)), "ok": ok, "scores": scores}
