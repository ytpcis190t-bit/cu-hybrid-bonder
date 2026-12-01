"""픽셀마다 깊이를 비교하는 래스터라이저.

면 단위로 앞뒤를 정하는 matplotlib 방식은 큰 면이 작은 요소를 덮는 오류가 생겼다
(트러블슈팅 기록 참조). 모든 폴리곤을 삼각형으로 쪼개 픽셀 단위로 깊이를 비교하면
이 문제가 원리적으로 사라진다. 투명 면(유리)은 불투명 면을 다 그린 뒤 먼 것부터 합성한다.

parts 형식: [(폴리곤 목록, (r, g, b)), ...] 또는 [(폴리곤 목록, 색, 투명도), ...]
"""
import numpy as np
from r3d import _nc, shade, cbox


def _basis(elev, azim):
    e, a = np.radians(elev), np.radians(azim)
    d = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
    right = np.cross([0.0, 0.0, 1.0], d)
    n = np.linalg.norm(right)
    right = right / n if n > 1e-9 else np.array([1.0, 0.0, 0.0])
    up = np.cross(d, right)
    return d, right, up


def _tris(parts, view, deck=None):
    """폴리곤을 삼각형으로 쪼개고 색·투명도를 입힌다"""
    V, C, A = [], [], []
    for item in parts:
        geom, color = item[0], item[1]
        al = item[2] if len(item) > 2 else 1.0
        if not len(geom):
            continue
        nrm, _ = _nc(geom)
        cols = shade(nrm, color, view)
        for poly, col in zip(geom, cols):
            for i in range(1, len(poly) - 1):
                V.append((poly[0], poly[i], poly[i + 1]))
                C.append(col); A.append(al)
    if deck is not None:                      # 데크 위 접촉 그림자
        for item in parts:
            if len(item) > 2 and item[2] < 1.0:
                continue
            for poly in item[0]:
                z = poly[:, 2].mean()
                if deck + 14 < z < deck + 300:
                    q = poly.copy(); q[:, 2] = deck + 0.6
                    for i in range(1, len(q) - 1):
                        V.append((q[0], q[i], q[i + 1]))
                        C.append(np.array([0.655, 0.665, 0.685])); A.append(1.0)
    return (np.asarray(V, dtype=np.float64), np.asarray(C, dtype=np.float64),
            np.asarray(A, dtype=np.float64))


def render_np(parts, elev, azim, zoom, center, bounds, W, H, floor=None,
              bg_top=(0.988, 0.992, 0.996), bg_bot=(0.894, 0.910, 0.933),
              deck=None, span=1.52):
    """W × H RGB 배열(0~1)을 돌려준다"""
    d, right, up = _basis(elev, azim)
    if floor is not None:
        fz, _ = floor
        parts = [(cbox(0, 60, fz - 12, 4200, 3200, 12), (0.838, 0.845, 0.856))] + list(parts)
    V, C, AL = _tris(parts, d, deck)

    lo, hi = np.array(bounds[0], float), np.array(bounds[1], float)
    r = (hi - lo).max() / 2.0 / zoom
    ctr = np.array(center, float)
    P = V.reshape(-1, 3)
    sx = P @ right - ctr @ right
    sy = P @ up - ctr @ up
    sz = P @ d
    half_h = r * span * H / max(W, H)
    half_w = half_h * W / H
    px = sx / half_w * (W / 2) + W / 2
    py = H / 2 - sy / half_h * (H / 2)
    TP = np.stack([px, py], 1).reshape(-1, 3, 2)
    TZ = sz.reshape(-1, 3)

    g = np.linspace(0.0, 1.0, H)[:, None]
    img = np.array(bg_top) * (1 - g) + np.array(bg_bot) * g
    img = np.repeat(img[:, None, :], W, axis=1).copy()
    zb = np.full((H, W), -1e18)

    xmin = TP[:, :, 0].min(1); xmax = TP[:, :, 0].max(1)
    ymin = TP[:, :, 1].min(1); ymax = TP[:, :, 1].max(1)
    keep = (xmax > 0) & (xmin < W) & (ymax > 0) & (ymin < H)
    opaque = np.nonzero(keep & (AL >= 0.999))[0]
    glass = np.nonzero(keep & (AL < 0.999))[0]
    glass = glass[np.argsort(TZ.mean(1)[glass])]          # 먼 것부터

    for k in list(opaque) + list(glass):
        a = AL[k]
        p = TP[k]; z = TZ[k]
        x0 = max(int(xmin[k]), 0); x1 = min(int(xmax[k]) + 2, W)
        y0 = max(int(ymin[k]), 0); y1 = min(int(ymax[k]) + 2, H)
        if x1 <= x0 or y1 <= y0:
            continue
        (ax_, ay), (bx, by), (cx_, cy) = p
        den = (by - cy) * (ax_ - cx_) + (cx_ - bx) * (ay - cy)
        if abs(den) < 1e-12:
            continue
        X = np.arange(x0, x1) + 0.5
        Y = (np.arange(y0, y1) + 0.5)[:, None]
        l0 = ((by - cy) * (X - cx_) + (cx_ - bx) * (Y - cy)) / den
        l1 = ((cy - ay) * (X - cx_) + (ax_ - cx_) * (Y - cy)) / den
        l2 = 1.0 - l0 - l1
        m = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
        if not m.any():
            continue
        zz = l0 * z[0] + l1 * z[1] + l2 * z[2]
        sub = zb[y0:y1, x0:x1]
        upd = m & (zz > sub)
        if not upd.any():
            continue
        if a >= 0.999:
            sub[upd] = zz[upd]
            img[y0:y1, x0:x1][upd] = C[k]
        else:
            tgt = img[y0:y1, x0:x1]
            tgt[upd] = tgt[upd] * (1 - a) + C[k] * a
    return np.clip(img, 0, 1)


def draw(fig, rect, parts, elev, azim, zoom, center, bounds,
         px_w, px_h, deck=None, span=1.52, ss=2, floor=None,
         bg_top=(0.988, 0.992, 0.996), bg_bot=(0.894, 0.910, 0.933)):
    """fig 의 rect 영역에 3D 장면을 그린다.
    parts 가 ("mix", 장면0, 장면1, a) 이면 두 장면을 따로 그려 화면 단위로 겹친다
    (반투명 외관을 서서히 없앨 때 부품끼리 앞뒤가 엉키는 문제를 피하기 위함)."""
    kw = dict(deck=deck, span=span, floor=floor, bg_top=bg_top, bg_bot=bg_bot)
    if isinstance(parts, tuple) and len(parts) == 4 and parts[0] == "mix":
        _, p0, p1, a = parts
        im = (render_np(p0, elev, azim, zoom, center, bounds, px_w * ss, px_h * ss, **kw) * (1 - a)
              + render_np(p1, elev, azim, zoom, center, bounds, px_w * ss, px_h * ss, **kw) * a)
    else:
        im = render_np(parts, elev, azim, zoom, center, bounds, px_w * ss, px_h * ss, **kw)
    if ss > 1:
        h, w, _ = im.shape
        im = im.reshape(h // ss, ss, w // ss, ss, 3).mean(axis=(1, 3))
    ax = fig.add_axes(rect)
    ax.imshow(im, interpolation="bilinear", aspect="auto")
    ax.set_xticks([]); ax.set_yticks([]); ax.axis("off")
    return ax
