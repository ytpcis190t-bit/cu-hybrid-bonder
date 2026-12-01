"""3D 기본 도형과 음영 계산.

모든 도형은 '폴리곤 목록'(각 폴리곤은 (k, 3) numpy 배열)으로 표현한다.
렌더러(zbuf.py)는 (폴리곤 목록, 색[, 투명도]) 묶음의 목록을 받아 그린다.

좌표계: x 폭, y 깊이, z 높이 (mm).
cbox / cyl 의 z 인자는 '바닥면 높이'다.
"""
import os
import numpy as np

FONT = next((f for f in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                         "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc")
             if os.path.exists(f)), None)

# 3점 조명: 주광(key) · 보조광(fill) · 역광(rim)
KEY = np.array([-0.45, -0.70, 0.85])
FILL = np.array([0.80, -0.30, 0.35])
RIM = np.array([0.20, 0.90, 0.40])
for _v in (KEY, FILL, RIM):
    _v /= np.linalg.norm(_v)
AMBIENT, K_KEY, K_FILL, K_RIM, K_SPEC = 0.42, 0.50, 0.16, 0.10, 0.10


# ----------------------------------------------------------------- 도형
def box(x0, y0, z0, x1, y1, z1):
    """모서리 두 점으로 정의한 직육면체 (면 6개, 바깥 방향 반시계)"""
    p = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                  [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], float)
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return [p[list(f)] for f in faces]


def cbox(cx, cy, z, w, d, h):
    """중심 (cx, cy), 바닥 높이 z, 크기 w × d × h 인 직육면체"""
    return box(cx - w / 2, cy - d / 2, z, cx + w / 2, cy + d / 2, z + h)


def _frame(axis):
    """축 방향 단위벡터와 그에 수직인 두 벡터"""
    if axis == "z":
        return np.array([0, 0, 1.0]), np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
    if axis == "x":
        return np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])
    return np.array([0, 1.0, 0]), np.array([0, 0, 1.0]), np.array([1.0, 0, 0])


def _circle(cx, cy, cz, r, axis="z", n=26):
    ax, u, v = _frame(axis)
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    c = np.array([cx, cy, cz], float)
    return c + r * (np.outer(np.cos(t), u) + np.outer(np.sin(t), v))


def _cap(cx, cy, cz, r, axis, n, fine=False):
    """원형 뚜껑을 동심원 띠로 분할 (가운데 원판 + 사다리꼴 띠)"""
    rings = max(1, int(np.ceil(r / 12.0))) if fine else (1 if r < 25 else (2 if r < 60 else 3))
    radii = [r * (k + 1) / rings for k in range(rings)]
    out = [_circle(cx, cy, cz, radii[0], axis, n)]
    for a, b in zip(radii[:-1], radii[1:]):
        ca = _circle(cx, cy, cz, a, axis, n)
        cb = _circle(cx, cy, cz, b, axis, n)
        for i in range(n):
            j = (i + 1) % n
            out.append(np.array([ca[i], ca[j], cb[j], cb[i]]))
    return out


def cyl(cx, cy, cz, r, h, axis="z", n=26, r2=None, cap=True, fine=False):
    """원기둥(또는 원뿔대). (cx, cy, cz) 는 아래 뚜껑 중심, axis 방향으로 h 만큼"""
    r2 = r if r2 is None else r2
    ax, _, _ = _frame(axis)
    off = ax * h
    lo = _circle(cx, cy, cz, r, axis, n)
    hi = _circle(cx, cy, cz, r2, axis, n) + off
    out = []
    for i in range(n):
        j = (i + 1) % n
        out.append(np.array([lo[i], lo[j], hi[j], hi[i]]))
    if cap:
        if cap != "top":
            out += [q[::-1].copy() for q in _cap(cx, cy, cz, r, axis, n, fine)]
        out += [q + off for q in _cap(cx, cy, cz, r2, axis, n, fine)]
    return out


def disc(cx, cy, z, r, n=48, fine=False):
    return _cap(cx, cy, z, r, "z", n, fine)


def merge(*groups):
    out = []
    for g in groups:
        out += g
    return out


def tile_quad(q, step=130.0):
    """큰 사각형 면을 step 크기 격자로 분할"""
    a, b, c, d = q
    nu = max(1, int(np.ceil(np.linalg.norm(b - a) / step)))
    nv = max(1, int(np.ceil(np.linalg.norm(d - a) / step)))
    out = []
    for i in range(nu):
        for j in range(nv):
            u0, u1, v0, v1 = i / nu, (i + 1) / nu, j / nv, (j + 1) / nv
            P = lambda u, v: a + (b - a) * u + (d - a) * v + (c - b - d + a) * u * v
            out.append(np.array([P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)]))
    return out


def rotz(geom, cx, cy, deg):
    """(cx, cy) 를 중심으로 z 축 회전"""
    t = np.radians(deg)
    R = np.array([[np.cos(t), -np.sin(t), 0], [np.sin(t), np.cos(t), 0], [0, 0, 1]])
    c = np.array([cx, cy, 0.0])
    return [(g - c) @ R.T + c for g in geom]


def move(geom, dx=0, dy=0, dz=0):
    d = np.array([dx, dy, dz], float)
    return [g + d for g in geom]


# ----------------------------------------------------------------- 음영
def _nc(geom):
    """각 폴리곤의 법선(Newell 방법)과 중심"""
    N, C = [], []
    for p in geom:
        q = np.roll(p, -1, axis=0)
        n = np.array([np.sum((p[:, 1] - q[:, 1]) * (p[:, 2] + q[:, 2])),
                      np.sum((p[:, 2] - q[:, 2]) * (p[:, 0] + q[:, 0])),
                      np.sum((p[:, 0] - q[:, 0]) * (p[:, 1] + q[:, 1]))])
        L = np.linalg.norm(n)
        N.append(n / L if L > 1e-12 else np.array([0, 0, 1.0]))
        C.append(p.mean(0))
    return np.array(N), np.array(C)


def shade(normals, color, view):
    """3점 조명 + 약한 반사광. view 는 카메라 쪽을 향하는 단위벡터"""
    col = np.asarray(color, float)
    n = np.asarray(normals, float).copy()
    flip = (n @ view) < 0          # 뒷면은 카메라 쪽으로 뒤집어 음영
    n[flip] *= -1
    lam = (AMBIENT + K_KEY * np.clip(n @ KEY, 0, 1)
           + K_FILL * np.clip(n @ FILL, 0, 1) + K_RIM * np.clip(n @ RIM, 0, 1))
    h = KEY + view
    h /= np.linalg.norm(h)
    spec = K_SPEC * np.clip(n @ h, 0, 1) ** 24
    out = col[None, :] * lam[:, None] + spec[:, None]
    return np.clip(out, 0, 1)
