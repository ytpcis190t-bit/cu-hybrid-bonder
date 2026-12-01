"""NCC 피듀셜 검출 + 2D 포물선 서브픽셀 보간 + 플랫필드 보정.

근거: 중간고사 22쪽 — OpenCV matchTemplate(TM_CCOEFF_NORMED) + 2D 포물선 서브픽셀 보간
"""
import cv2
import numpy as np


def flat_field(img, flat):
    """플랫필드 보정: 균일 조명에서 찍은 영상(flat)으로 나눠 조명 기울기를 없앤다."""
    f = flat.astype(np.float32)
    return (img.astype(np.float32) / np.maximum(f / f.mean(), 1e-6)).astype(np.float32)


def _parabolic_peak(c_m, c_0, c_p):
    """세 점 (−1, 0, +1) 의 포물선 꼭짓점 위치 (−0.5 ~ +0.5)."""
    denom = c_m - 2 * c_0 + c_p
    return 0.0 if denom == 0 else 0.5 * (c_m - c_p) / denom


def detect_mark(img, template, min_score=0.5):
    """영상에서 마크 중심 (x, y) [px] 와 NCC 점수를 찾는다.

    반환: (x_px, y_px, score). 점수가 min_score 보다 낮으면 x, y 는 nan.
    """
    res = cv2.matchTemplate(img.astype(np.float32), template.astype(np.float32),
                            cv2.TM_CCOEFF_NORMED)
    _, score, _, (ix, iy) = cv2.minMaxLoc(res)
    if score < min_score:
        return float("nan"), float("nan"), float(score)
    dx = dy = 0.0
    if 0 < ix < res.shape[1] - 1:
        dx = _parabolic_peak(res[iy, ix - 1], res[iy, ix], res[iy, ix + 1])
    if 0 < iy < res.shape[0] - 1:
        dy = _parabolic_peak(res[iy - 1, ix], res[iy, ix], res[iy + 1, ix])
    th, tw = template.shape
    return ix + dx + (tw - 1) / 2, iy + dy + (th - 1) / 2, float(score)
