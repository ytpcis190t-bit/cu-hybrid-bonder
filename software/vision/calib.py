"""픽셀 → 스테이지 좌표 아핀 캘리브레이션.

근거: 중간고사 22쪽 — 스테이지를 5×5 격자(±500 µm)로 움직이며 마크를 찍고,
최소제곱으로 2×3 행렬을 추정 (배율·회전·전단 포함).
"""
import numpy as np


def fit_affine(px_xy, stage_xy_um):
    """픽셀 좌표 (N,2) → 스테이지 좌표 [µm] (N,2) 의 2×3 아핀 행렬 A 를 최소제곱으로 구한다.

        [x_um, y_um]ᵀ = A · [x_px, y_px, 1]ᵀ
    """
    px = np.asarray(px_xy, float)
    st = np.asarray(stage_xy_um, float)
    design = np.hstack([px, np.ones((len(px), 1))])
    sol, *_ = np.linalg.lstsq(design, st, rcond=None)
    return sol.T


def apply_affine(A, px_xy):
    px = np.atleast_2d(np.asarray(px_xy, float))
    return px @ A[:, :2].T + A[:, 2]


def nominal_affine(um_per_px=0.69):
    """보정 전 가정: 배율만 알고 회전·전단은 0 이라고 보는 행렬."""
    return np.array([[um_per_px, 0.0, 0.0], [0.0, um_per_px, 0.0]])


def true_camera_affine(um_per_px=0.69, scale_err=0.002, rot_deg=0.25, shear=0.001, offset_um=(0, 0)):
    """시뮬레이션용 '실제' 카메라 행렬 (배율 오차, 회전 0.25°, 전단 포함)."""
    r = np.deg2rad(rot_deg)
    R = np.array([[np.cos(r), -np.sin(r)], [np.sin(r), np.cos(r)]])
    S = np.array([[1 + scale_err, shear], [0, 1 - scale_err]])
    M = um_per_px * R @ S
    return np.hstack([M, np.asarray(offset_um, float).reshape(2, 1)])
