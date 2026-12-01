import os
"""Cu-Cu 하이브리드 본더 Rev.A 형상 모델과 도면용 래스터라이저.

build() 는 [(폴리곤 목록, 색, 부품 번호), ...] 와 풍선 지시점(anchors)을 돌려준다.
raster() 는 픽셀 단위 깊이 비교로 음영 이미지 또는 은선 제거 선도를 만든다.
윤곽선은 (1) 부품이 바뀌는 곳 (2) 면 방향이 꺾이는 곳 (3) 깊이가 튀는 곳에서 검출한다.

좌표: 정반 윗면 z = 0, 장비 중심 x = 0, 앞쪽이 −y. 단위 mm.
"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "render"))
from r3d import cbox, cyl, _nc, shade, KEY          # noqa: E402
from zbuf import _basis                              # noqa: E402

C = dict(granite=(0.17, 0.17, 0.19), rubber=(0.07, 0.07, 0.08), alu=(0.70, 0.71, 0.74),
         alu2=(0.60, 0.61, 0.64), steel=(0.52, 0.54, 0.57), black=(0.12, 0.12, 0.13),
         sus=(0.74, 0.75, 0.77), cu=(0.72, 0.42, 0.25), cer=(0.93, 0.91, 0.86),
         macor=(0.95, 0.93, 0.87), wc=(0.33, 0.34, 0.36), si=(0.36, 0.42, 0.58),
         motor=(0.09, 0.09, 0.10), quartz=(0.70, 0.80, 0.92), brass=(0.82, 0.66, 0.28),
         dark=(0.30, 0.31, 0.34))

BOM = [(1, "베이스 정반", "화강암 800×600×80", 1), (2, "방진 마운트", "고무 Ø70", 4),
       (3, "XY 스테이지", "Al 6061 · 리니어 가이드", 1), (4, "θ 스테이지", "흑색 아노다이징", 1),
       (5, "진공 챔버 (절개 도시)", "SUS304 · 10$^{-3}$ Torr", 1), (6, "하부 히터 플레이트", "Cu C1100 · 시스 히터", 1),
       (7, "하부 진공 척", "Al$_2$O$_3$ 세라믹", 1), (8, "갠트리", "Al 6061 · 칼럼 2 + 빔", 1),
       (9, "Z축 유닛", "LM 가이드 · 볼스크류 Ø16", 1), (10, "Z축 서보 모터", "AC 서보 400 W", 1),
       (11, "로드셀", "200 N FS", 1), (12, "짐벌 레벨링 유닛", "평행도 보정", 1),
       (13, "냉각 재킷", "Cu · 수랭", 1), (14, "단열재", "MACOR · t 10", 1),
       (15, "상부 히터 블록", "Cu C1100 · 카트리지 2 ea", 1), (16, "본딩 툴", "WC · 진공 흡착 Ø1.0", 1),
       (17, "상·하 정렬 카메라", "2시야 광학 · 슬라이드", 1), (18, "진공 포트 · 게이트 밸브", "KF40 · 게이지", 1)]

HX, HY = 0.0, -60.0          # 척·헤드 중심
WAFER_TOP = 181.8
STROKE = 65.0
DIE_REST = WAFER_TOP + STROKE          # 대기 위치에서 다이 아랫면
LID_Z = 270.0
CH = 380.0                              # 챔버 외곽 (내부 360)

# (부품 번호, 형상, 크기, 높이, 색)  아래에서 위로
HEAD = [(None, "box", 10, 0.8, "si"), (16, "box", 56, 12, "wc"), (15, "box", 76, 24, "cu"),
        (14, "cyl", 40, 10, "macor"), (13, "cyl", 42, 16, "cu"), (12, "cyl", 40, 18, "dark"),
        (11, "cyl", 30, 22, "steel")]


def head_levels(explode=0.0):
    z, out = DIE_REST, []
    for i, (no, kind, s, h, col) in enumerate(HEAD):
        z += explode * (i > 0)
        out.append((no, kind, s, h, col, z))
        z += h
    return out, z


def build(explode=0.0, head_only=False):
    it, an = [], {}

    def add(geom, col, no=None, anchor=None):
        it.append((geom, C[col] if isinstance(col, str) else col, no))
        if no is not None and anchor is not None and no not in an:
            an[no] = np.array(anchor, float)

    # 헤드
    lev, ztop = head_levels(explode)
    for no, kind, s, h, col, z in lev:
        g = cbox(HX, HY, z, s, s, h) if kind == "box" else cyl(HX, HY, z, s, h, n=40)
        add(g, col, no, (HX + s / 2 if kind == "box" else HX + s * 0.71, HY - s * 0.71 if kind == "cyl" else HY - s / 2, z + h / 2))
    hz = [l for l in lev if l[0] == 15][0][5]
    for sx in (-20, 20):                                   # 카트리지 히터 단자
        add(cyl(HX + sx, HY - 38, hz + 12, 4, 14, axis="y", n=14), C["steel"])
        add(cyl(HX + sx, HY - 38 - 14 * 0, hz + 12, 4, -10, axis="y", n=14), C["steel"])
    cz = [l for l in lev if l[0] == 13][0][5]
    for sx in (-1, 1):                                     # 냉각수 니플
        add(cyl(HX + sx * 42, HY, cz + 8, 3.5, sx * 18, axis="x", n=12), C["brass"])
    if head_only:
        return it, an

    # 1 정반 · 2 마운트
    add(cbox(0, 0, -80, 800, 600, 80), "granite", 1, (-260, -300, -50))
    for sx in (-1, 1):
        for sy in (-1, 1):
            add(cyl(sx * 340, sy * 240, -140, 35, 60, n=32), "rubber", 2 if (sx, sy) == (-1, -1) else None,
                (sx * 340 - 25, sy * 240 - 25, -110))
    # 3 XY 스테이지
    add(cbox(HX, HY, 0, 560, 260, 20), "alu", 3, (HX - 200, HY - 130, 10))
    for dy in (-90, 90):
        add(cbox(HX, HY + dy, 20, 540, 22, 14), "steel")
    add(cbox(HX, HY, 34, 300, 240, 22), "alu2")
    for dx in (-100, 100):
        add(cbox(HX + dx, HY, 56, 22, 220, 14), "steel")
    add(cbox(HX, HY, 70, 260, 260, 25), "alu")
    add(cyl(HX - 340, HY - 90, 26, 22, 60, axis="x", n=24), "motor")
    add(cyl(HX - 60, HY - 170, 60, 22, -50, axis="y", n=24), "motor")
    # 4 θ 스테이지
    add(cbox(HX, HY, 95, 220, 220, 20), "black")
    add(cyl(HX, HY, 115, 95, 30, n=48), "black", 4, (HX - 70, HY - 64, 130))
    # 5 진공 챔버 (앞판 절개)
    add(cbox(HX, HY, 145, CH, CH, 8), "sus", 5, (HX - 190, HY - 150, 210))
    add(cbox(HX - 185, HY, 153, 10, CH, LID_Z - 153), "sus")
    add(cbox(HX + 185, HY, 153, 10, CH, LID_Z - 153), "sus")
    add(cbox(HX, HY + 185, 153, CH - 20, 10, LID_Z - 153), "sus")
    add(cbox(HX, HY + 134, LID_Z, CH, 112, 8), "sus")              # 뚜껑 (앞쪽 절개)
    for sx in (-1, 1):
        add(cbox(HX + sx * 134, HY - 39, LID_Z, 112, 154, 8), "sus")
    add(cyl(HX - 190, HY + 40, 205, 30, -6, axis="x", n=32), "quartz")   # 석영 뷰포트
    # 6 하부 히터 · 7 척 · 웨이퍼
    add(cyl(HX, HY, 153, 85, 18, n=56), "cu", 6, (HX - 60, HY - 60, 162))
    add(cyl(HX, HY, 171, 82, 10, n=56), "cer", 7, (HX + 58, HY - 58, 176))
    add(cyl(HX, HY, 181, 75, 0.8, n=56, fine=True), "si")
    # 8 갠트리
    for sx in (-1, 1):
        add(cbox(sx * 340, 90, 0, 80, 120, 560), "alu", 8 if sx > 0 else None, (380, 50, 330))
    add(cbox(0, 90, 560, 760, 120, 80), "alu")
    # 9 Z축 유닛
    add(cbox(0, 22, 330, 200, 16, 230), "alu2", 9, (60, 14, 450))
    for dx in (-55, 55):
        add(cbox(dx, 10, 345, 16, 10, 210), "steel")
    add(cyl(0, 10, 345, 8, 215, n=16), "steel")
    add(cbox(0, -2, 335, 140, 14, 110), "dark")                     # 캐리지
    add(cbox(HX, HY + 20, 349.6 + 30 - 30, 110, 90, 30), "alu2")    # 헤드 암
    # 10 서보
    add(cyl(0, 22, 640, 18, 14, n=24), "steel")
    add(cyl(0, 22, 654, 30, 105, n=32), "motor", 10, (0, -8, 740))
    # 17 정렬 카메라 (오른쪽 슬라이드)
    add(cbox(330, HY - 150, 0, 30, 30, 280), "alu")
    add(cbox(260, HY - 150, 280, 170, 34, 10), "alu2")
    add(cbox(200, HY - 150, 268, 60, 40, 22), "black", 17, (195, HY - 170, 275))
    add(cyl(200, HY - 150, 290, 9, 12, n=20), "steel")
    # 18 진공 포트 · 게이트 밸브 · 게이지
    add(cyl(HX + 190, HY + 60, 215, 22, 40, axis="x", n=28), "sus", 18, (HX + 220, HY + 40, 215))
    add(cbox(HX + 260, HY + 60, 175, 70, 90, 90), "black")
    add(cyl(HX + 320, HY + 60, 205, 20, 50, axis="x", n=24), "sus")
    add(cbox(HX + 290, HY + 60, 265, 40, 30, 50), "black")
    return it, an


# ------------------------------------------------------------- 투영
def fit(items, elev, azim, W, H, margin=0.06):
    """장면 전체가 W×H 안에 들어가는 배율과 중심"""
    d, r, u = _basis(elev, azim)
    P = np.vstack([np.vstack(g) for g, _, _ in items])
    x, y = P @ r, P @ u
    s = min(W * (1 - 2 * margin) / (x.max() - x.min()), H * (1 - 2 * margin) / (y.max() - y.min()))
    return s, ((x.max() + x.min()) / 2, (y.max() + y.min()) / 2)


def projector(elev, azim, W, H, scale, center, off=(0, 0)):
    d, r, u = _basis(elev, azim)

    def f(p):
        p = np.atleast_2d(p)
        return np.stack([W / 2 + (p @ r - center[0]) * scale + off[0],
                         H / 2 - (p @ u - center[1]) * scale + off[1]], 1)
    return f


def raster(items, elev, azim, W, H, scale, center, off=(0, 0), mode="shade", ss=2,
           bg=(1, 1, 1), edge=(0.08, 0.08, 0.10), ncos=0.80, zthr=12.0, alpha_bg=False):
    """mode="shade": 음영 + 윤곽선, mode="line": 흰 면 + 은선 제거 윤곽선.
    alpha_bg=True 면 배경이 투명한 RGBA 를 돌려준다."""
    d, rgt, up = _basis(elev, azim)
    Ws, Hs, s = W * ss, H * ss, scale * ss
    img = np.ones((Hs, Ws, 3)) * np.array(bg)
    zb = np.full((Hs, Ws), -1e18)
    idb = np.full((Hs, Ws), -1, int)
    nb = np.zeros((Hs, Ws, 3))
    for pid, (geom, col, _) in enumerate(items):
        nrm, _ = _nc(geom)
        cols = shade(nrm, col, d) if mode == "shade" else np.ones((len(geom), 3))
        nf = nrm * np.where((nrm @ d) < 0, -1, 1)[:, None]
        for poly, c, n in zip(geom, cols, nf):
            X = Ws / 2 + (poly @ rgt - center[0]) * s + off[0] * ss
            Y = Hs / 2 - (poly @ up - center[1]) * s + off[1] * ss
            Z = poly @ d
            for i in range(1, len(poly) - 1):
                tx = (X[0], X[i], X[i + 1]); ty = (Y[0], Y[i], Y[i + 1]); tz = (Z[0], Z[i], Z[i + 1])
                x0 = max(int(min(tx)), 0); x1 = min(int(max(tx)) + 2, Ws)
                y0 = max(int(min(ty)), 0); y1 = min(int(max(ty)) + 2, Hs)
                if x1 <= x0 or y1 <= y0:
                    continue
                den = (ty[1] - ty[2]) * (tx[0] - tx[2]) + (tx[2] - tx[1]) * (ty[0] - ty[2])
                if abs(den) < 1e-9:
                    continue
                xs = np.arange(x0, x1) + 0.5
                ys = (np.arange(y0, y1) + 0.5)[:, None]
                l0 = ((ty[1] - ty[2]) * (xs - tx[2]) + (tx[2] - tx[1]) * (ys - ty[2])) / den
                l1 = ((ty[2] - ty[0]) * (xs - tx[2]) + (tx[0] - tx[2]) * (ys - ty[2])) / den
                l2 = 1 - l0 - l1
                m = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
                zz = l0 * tz[0] + l1 * tz[1] + l2 * tz[2]
                sub = zb[y0:y1, x0:x1]
                upd = m & (zz > sub + 1e-6)
                if not upd.any():
                    continue
                sub[upd] = zz[upd]
                img[y0:y1, x0:x1][upd] = c
                idb[y0:y1, x0:x1][upd] = pid
                nb[y0:y1, x0:x1][upd] = n
    # 윤곽선
    def sh(A, dy, dx):
        P = np.pad(A, [(1, 1), (1, 1)] + [(0, 0)] * (A.ndim - 2), mode="edge")
        return P[1 + dy:1 + dy + Hs, 1 + dx:1 + dx + Ws]
    E = np.zeros((Hs, Ws), bool)
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        ib = sh(idb, dy, dx)
        e = idb != ib
        both = (idb >= 0) & (ib >= 0)
        e |= both & ((nb * sh(nb, dy, dx)).sum(-1) < ncos)
        e |= both & (np.abs(zb - sh(zb, dy, dx)) > zthr)
        E |= e
    img[E] = edge
    if ss > 1:
        img = img.reshape(H, ss, W, ss, 3).mean(axis=(1, 3))
        cov = ((idb >= 0) | E).reshape(H, ss, W, ss).mean(axis=(1, 3))
    else:
        cov = ((idb >= 0) | E).astype(float)
    if alpha_bg:
        return np.dstack([img, cov])
    return img
