import os
"""CAD_11 제어반 CP-1 배치도: 내부 정면도 · 문 정면도 · B-B 단면 · 평면 배치 · BOM · 검사 결과"""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import cad, revb, cabinet as cb
from revb import Part
from sheet import (sheet, save, text, line, centerline, dim_h, dim_v, notes, table, panel, image, balloon, INK)
from matplotlib.patches import Arc, Polygon

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "drawings")
CHK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checks")
CUT_X = -480.0                       # B-B 절단면 (x = −480, 오른쪽 측벽 쪽을 봄)


def render(parts, el, az, W, H, s, ctr, door_deg=0.0, **kw):
    it, _ = cb.items(parts, door_deg)
    img = cad.raster(it, el, az, W, H, s, ctr, ss=2, alpha_bg=True, **kw)
    return img, cad.projector(el, az, W, H, s, ctr)


def clip_x(parts, x_cut):
    """x ≥ x_cut 쪽만 남긴 상자 (단면도용). 원기둥은 중심이 남는 쪽일 때만 둔다."""
    out = []
    for p in parts:
        lo, hi = p.bbox()
        if hi[0] <= x_cut:
            continue
        if p.kind == "box" and lo[0] < x_cut:
            cx, cy, z, w, d, h = p.p
            x0, x1 = x_cut, cx + w / 2
            q = Part(p.no, p.name, "box", ((x0 + x1) / 2, cy, z, x1 - x0, d, h), p.col, p.grp)
            out.append(q)
        elif p.kind == "box" or p.p[0] >= x_cut:
            out.append(p)
    return out


def balloons(ax, pj, off, specs, x_col, y0, y1, side):
    """specs: [(번호, (x, y, z) 지시점)] → 지시점 높이 순으로 세로로 고르게 배치"""
    pts = [(no, pj(np.array(a, float))[0] + off) for no, a in specs]
    pts.sort(key=lambda t: t[1][1])
    n, gap = len(pts), 44.0
    ys = [min(max(p[1][1], y0), y1) for p in pts]
    for _ in range(50):                       # 지시점 높이에 맞추되 서로 gap 이상 띄움
        for i in range(1, n):
            ys[i] = max(ys[i], ys[i - 1] + gap)
        for i in range(n - 2, -1, -1):
            ys[i] = min(ys[i], ys[i + 1] - gap)
        ys = [min(max(v, y0), y1) for v in ys]
    for i, (no, (px, py)) in enumerate(pts):
        by = ys[i]
        bx = x_col
        ex = bx + (15 if side == "L" else -15)
        line(ax, [ex, px], [by, py], lw=0.6)
        ax.plot([px], [py], "o", ms=3, color=INK, zorder=5)
        balloon(ax, bx, by, no, r=15, size=10.5)


def cad11(path, res):
    fig, ax = sheet()
    P = cb.model()
    static = [p for p in cb.STATIC(P) if p.no != 42]

    # ---------------- A. 내부 정면도 (문 제거)
    AX, AY, AW, AH = 40, 40, 660, 1000
    panel(ax, AX, AY, AW, AH, "CP-1 제어반 내부 배치  ·  정면도 (문 제거)", fc=True)
    s = 1.12
    W, H = 460, 940
    ox, oy = AX + (AW - W) / 2, AY + 45
    img, pj = render(static, 0, -90, W, H, s, (-590.0, 290.0))
    image(ax, img, ox, oy, W, H)
    off = np.array([ox, oy])
    left = [(40, (-730, cb.PY - 60, 520)), (27, (-684, cb.PY - 80, 560)), (28, (-644, cb.PY - 80, 520)),
            (31, (-690, cb.PY - 66, 340)), (32, (-647, cb.PY - 64, 320)), (35, (-660, cb.PY - 66, 160)),
            (25, (-768, cb.Y0, 60))]
    right = [(29, (-571, cb.PY - 80, 540)), (30, (-500, cb.PY - 52, 520)), (33, (-542, cb.PY - 88, 356)),
             (34, (-480, cb.PY - 58, 380)), (39, (-451, -65, 400)), (36, (-555, cb.PY - 62, 150)),
             (37, (-500, cb.PY - 78, 130)), (38, (-476, -80, 175))]
    balloons(ax, pj, off, left, AX + 40, AY + 150, AY + AH - 90, "L")
    balloons(ax, pj, off, right, AX + AW - 40, AY + 150, AY + AH - 90, "R")
    # B-B 절단선
    a, b = pj(np.array([CUT_X, 0, 690.0]))[0] + off, pj(np.array([CUT_X, 0, -110.0]))[0] + off
    centerline(ax, a[0], a[1] - 6, b[0], b[1] + 6, lw=0.9)
    for yy in (a[1] - 6, b[1] + 6):
        ax.annotate("", xy=(a[0] + 22, yy), xytext=(a[0], yy), arrowprops=dict(arrowstyle="-|>", lw=1.0, color=INK))
        text(ax, a[0] - 12, yy, "B", 11, ha="center", bold=True)

    # ---------------- B. 문 정면도
    BX, BY, BW, BH = 720, 40, 280, 520
    panel(ax, BX, BY, BW, BH, "문 정면도", fc=True)
    s2 = 0.54
    W2, H2 = 230, 440
    ox2, oy2 = BX + 30, BY + 35
    img, pj2 = render([p for p in P if p.no != 42], 0, -90, W2, H2, s2, (-594.0, 290.0))
    image(ax, img, ox2, oy2, W2, H2)
    o2 = np.array([ox2, oy2])
    f = lambda X, Y, Z: pj2(np.array([X, Y, Z], float))[0] + o2
    p0, p1 = f(cb.X0, 0, cb.FLOOR), f(cb.X1, 0, cb.FLOOR)
    dim_h(ax, p0[0], p1[0], p0[1], p0[1] + 22, "360", size=10)
    t1 = f(cb.X0, 0, cb.Z1)
    dim_v(ax, p0[1], t1[1], p0[0], p0[0] - 18, "780", size=10)
    q = f(-625, cb.FY - 1.2, 615)
    text(ax, q[0], q[1], "CONTROL PANEL  CP-1", 5.2, ha="center", color="#222222")
    for no, a3 in ((26, (-437, cb.FY - 2, 593)), (41, (-520, cb.FY - 6, 455)), (25, (-432, cb.FY - 22, 300))):
        q = f(*a3)
        bx, by = BX + BW - 16, q[1]
        line(ax, [bx - 15, q[0]], [by, q[1]], lw=0.6)
        ax.plot([q[0]], [q[1]], "o", ms=3, color=INK, zorder=5)
        balloon(ax, bx, by, no, r=13, size=9.5)

    # ---------------- C. B-B 단면 (오른쪽 측벽 안쪽)
    CX, CY, CW, CH = 1010, 40, 230, 520
    panel(ax, CX, CY, CW, CH, "B-B 단면 (오른쪽 측벽)", fc=True)
    sec = clip_x([p for p in P if p.no != 42], CUT_X)
    W3, H3 = 190, 440
    ox3, oy3 = CX + 34, CY + 35
    img, pj3 = render(sec, 0, 180, W3, H3, s2, (-(-63.0), 290.0))
    image(ax, img, ox3, oy3, W3, H3)
    o3 = np.array([ox3, oy3])
    g = lambda X, Y, Z: pj3(np.array([X, Y, Z], float))[0] + o3
    d0, d1 = g(-420, cb.Y1, cb.FLOOR), g(-420, cb.FY, cb.FLOOR)
    dim_h(ax, d0[0], d1[0], d0[1], d0[1] + 22, "262 (문 포함)", size=9.5)
    for no, a3 in ((39, (-451, -15, 440)), (38, (-476, -50, 219))):
        q = g(*a3)
        bx, by = CX + 20, q[1] - 40
        line(ax, [bx + 13, q[0]], [by, q[1]], lw=0.6)
        ax.plot([q[0]], [q[1]], "o", ms=3, color=INK, zorder=5)
        balloon(ax, bx, by, no, r=13, size=9.5)
    text(ax, CX + CW / 2, CY + CH - 14, "← 뒤  ·  앞 (문) →", 9.5, ha="center", color="#555555")

    # ---------------- D. 평면 배치
    DX, DY, DW, DH = 720, 580, 520, 460
    panel(ax, DX, DY, DW, DH, "평면 배치  ·  장비 본체 + 제어반 (문 개방 궤적)", fc=True)
    M = revb.model("final")
    it_m, _ = revb.items(M, cutaway=False)
    it_c, _ = cb.items(P)
    s4 = 0.405
    W4, H4 = 470, 380
    ox4, oy4 = DX + 20, DY + 40
    ctr = (-247.0, -130.0)
    img = cad.raster(it_m + it_c, 90, -90, W4, H4, s4, ctr, ss=2, alpha_bg=True, zthr=20)
    image(ax, img, ox4, oy4, W4, H4)
    pj4 = cad.projector(90, -90, W4, H4, s4, ctr)
    o4 = np.array([ox4, oy4])
    h = lambda X, Y: pj4(np.array([X, Y, 0.0]))[0] + o4
    hc = h(*cb.HINGE)
    r = (cb.X1 - 1 - cb.HINGE[0]) * s4
    ax.add_patch(Arc((hc[0], hc[1]), 2 * r, 2 * r, theta1=0, theta2=105, lw=0.9, ls=(0, (5, 3)), color="#2266aa"))
    e = h(cb.HINGE[0] + (cb.X1 - 1 - cb.HINGE[0]) * math.cos(math.radians(105)),
          cb.HINGE[1] - (cb.X1 - 1 - cb.HINGE[0]) * math.sin(math.radians(105)))
    line(ax, [hc[0], e[0]], [hc[1], e[1]], lw=0.9, color="#2266aa", ls="--")
    R = cb.X1 - 1 - cb.HINGE[0]
    m = h(cb.HINGE[0] + R * math.cos(math.radians(55)), cb.HINGE[1] - R * math.sin(math.radians(55)))
    text(ax, m[0] + 10, m[1] + 8, "문 열림 105°", 9.5, color="#2266aa")
    a0, a1, a2, a3 = h(cb.X0, -270), h(cb.X1, -270), h(-295, -270), h(295, -270)
    yb = h(0, -560)[1]
    dim_h(ax, a0[0], a1[0], a0[1], yb, "360", size=9.5)
    dim_h(ax, a1[0], a2[0], a0[1], yb, "115", size=9.5)
    dim_h(ax, a2[0], a3[0], a2[1], yb, "590 (본체, KPI ≤ 600)", size=9.5)
    dim_h(ax, a0[0], a3[0], a0[1], yb + 26, "1065 (설치 폭)", size=9.5)
    b0, b1 = h(295, -270), h(295, 270)
    dim_v(ax, b0[1], b1[1], b0[0], b0[0] + 18, "540", size=9.5, side="right")
    q = h(-340, 40)
    balloon(ax, q[0], q[1] - 34, 42, r=12, size=9)
    line(ax, [q[0], q[0]], [q[1] - 22, q[1]], lw=0.6)

    # ---------------- BOM · 주기
    rows = [[str(n), a, b, str(qn)] for n, a, b, qn in cb.BOM_C]
    table(ax, 1255, 40, [("No.", 42), ("품명", 168), ("규격", 370), ("수량", 46)], rows, rh=25.2,
          head_h=26, size=9.4, aligns=["center", "left", "left", "center"])
    notes(ax, 1255, 530, 626, 270, "배치 기준", [
        "장비 본체 590 × 540 그대로 (KPI ≤ 600) · 제어반은 정반 왼쪽 115 mm 에 따로 섬",
        "함체 360 × 240 × 740 · 문 22 · 받침 40 → 설치 360 × 262 × 780",
        "행 배치 (위 → 아래): 전원 입력 → 안전 회로 → 전원 · 드라이브 → 단자대",
        "문: 주 스위치 (OFF 에서만 열림) · 램프 3 · RESET (수동 리셋)",
        "SSR · 실시간 제어기는 오른쪽 측벽 보조판 (영상 ⑤ 모델에서는 생략)",
        "덕트 안 전선 · 단자 번호는 도시 생략 (회로는 WIR_01 · WIR_02)"], size=10, gap=31, title_size=12.5)
    dm = res["door_inner_sweep_min"]
    mg = min(r_["min_gap"] for r_ in res["machine"])
    notes(ax, 1255, 810, 626, 230, "검사 결과  (CadQuery 솔리드 · OCC 거리)", [
        f"제어반 {res['parts']} 솔리드 · 품목 {res['bom_items']} : 서로 다른 품목 간 겹침 0 건",
        f"문 개방 0 ~ 105° (8 자세): 함체 · 장비와 겹침 0 건, 문 안쪽 부품 최소 틈 {dm[1]:.0f} mm",
        f"장비 5 자세 (대기 · 접합 · XY ±10 · 카메라 삽입): 겹침 0 건, 최소 틈 {mg:.1f} mm",
        "발열 평균 ≈ 65 W (가정) → 함체 표면 ≈ 1.0 m² 자연 대류, 내부 상승 ≈ 11 K"],
        size=10, gap=31, title_size=12.5)
    save(fig, path)


if __name__ == "__main__":
    res = json.load(open(os.path.join(CHK, "cabinet_check.json")))
    cad11(os.path.join(OUT, "CAD_11_제어반배치.png"), res)
    print("ok")
