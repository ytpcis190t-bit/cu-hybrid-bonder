"""합성 피듀셜 영상 생성 (카메라 대신 쓰는 디지털 트윈 영상).

근거: 중간고사 22쪽 발표 노트
    50 µm 십자 마크 · 0.69 µm/px (3.45 µm 픽셀 ÷ 5×) · PSF σ 1.6 px
    읽기 잡음 σ 4 DN · 무작위 서브픽셀 이동 · 회전 0.5°
"""
from dataclasses import dataclass

import numpy as np
from scipy.special import erf


@dataclass
class OpticsParams:
    um_per_px: float = 0.69
    mark_um: float = 50.0          # 십자 마크 전체 길이
    line_um: float = 8.0           # 십자 선 두께 [가정]
    psf_sigma_px: float = 1.6
    read_noise_dn: float = 4.0
    background_dn: float = 60.0
    mark_dn: float = 200.0
    roi_px: int = 160              # 합성 영상 크기 (실제 시야 1.7 × 1.4 mm 중 마크 주변만)


def _blurred_bar(u, v, half_len, half_w, sigma):
    """가우시안 PSF 로 흐려진 직사각형 막대의 밝기 (0–1). 해석식이라 서브픽셀 위치가 정확하다."""
    k = 1 / (np.sqrt(2) * sigma)
    fu = 0.5 * (erf((half_len - u) * k) + erf((half_len + u) * k))
    fv = 0.5 * (erf((half_w - v) * k) + erf((half_w + v) * k))
    return fu * fv


def render_mark(center_px=(80.0, 80.0), theta_deg=0.0, illum_gradient=0.0,
                p: OpticsParams = OpticsParams(), rng=None, noise=True):
    """마크 중심이 center_px (x, y) [px] 인 영상을 만든다. 반환: float32 영상 [DN].

    illum_gradient: 시야 가로 방향 조명 기울기 (예: 0.06 = 6 %)
    """
    rng = rng if rng is not None else np.random.default_rng()
    n = p.roi_px
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
    x = xx - center_px[0]
    y = yy - center_px[1]
    th = np.deg2rad(theta_deg)
    u = np.cos(th) * x + np.sin(th) * y
    v = -np.sin(th) * x + np.cos(th) * y
    half_len = p.mark_um / 2 / p.um_per_px
    half_w = p.line_um / 2 / p.um_per_px
    b1 = _blurred_bar(u, v, half_len, half_w, p.psf_sigma_px)
    b2 = _blurred_bar(v, u, half_len, half_w, p.psf_sigma_px)
    mark = b1 + b2 - b1 * b2          # 두 막대의 합집합 (겹친 중심부 중복 제거)
    img = p.background_dn + (p.mark_dn - p.background_dn) * mark
    if illum_gradient:
        ramp = 1 + illum_gradient * (np.arange(n) / (n - 1) - 0.5)
        img = img * ramp[None, :]
    if noise:
        img = img + rng.normal(0, p.read_noise_dn, img.shape)
    return img.astype(np.float32)


def make_template(p: OpticsParams = OpticsParams(), size_px=None):
    """검출용 템플릿: 잡음 없는 마크를 가운데에 둔 작은 영상."""
    size = size_px or int(round(p.mark_um / p.um_per_px * 1.4)) | 1   # 홀수 크기
    q = OpticsParams(**{**p.__dict__, "roi_px": size})
    c = (size - 1) / 2
    return render_mark((c, c), 0.0, p=q, noise=False)
