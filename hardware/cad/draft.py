import os
"""부품도: CAD_04 상부 히터 블록 · CAD_05 본딩 툴 (GD&T · 표면 거칠기 · 열 계산)"""
import numpy as np
from matplotlib.patches import Rectangle, Circle, Polygon
import cad
from r3d import cbox, cyl
from sheet import (sheet, save, text, line, centerline, hidden, dim_h, dim_v, notes, panel,
                   image, hatch_rect, arrow, INK)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "drawings")


def fcf(ax, x, y, rows, cw=(30, 46, 26), rh=24):
    """기하 공차 기입 틀. rows: [(기호, 값, 데이텀 or None)]"""
    for i, (sym, val, dat) in enumerate(rows):
        yy = y + i * rh
        ws = cw if dat else cw[:2]
        xx = x
        for j, w in enumerate(ws):
            ax.add_patch(Rectangle((xx, yy), w, rh, fill=False, ec=INK, lw=0.9, zorder=8))
            xx += w
        cx, cy = x + cw[0] / 2, yy + rh / 2
        if sym == "flat":
            ax.add_patch(Polygon([(cx - 8, cy + 4), (cx + 4, cy + 4), (cx + 8, cy - 4), (cx - 4, cy - 4)],
                                 fill=False, ec=INK, lw=1.0, zorder=8))
        else:                                                      # 평행도
            for d in (-3, 3):
                line(ax, [cx - 6 + d, cx + 2 + d], [cy + 6, cy - 6], lw=1.0, zorder=8)
        text(ax, x + cw[0] + cw[1] / 2, cy, val, 10, ha="center")
        if dat:
            text(ax, x + cw[0] + cw[1] + cw[2] / 2, cy, dat, 10, ha="center")


def datum(ax, x, y, lab):
    ax.add_patch(Polygon([(x - 7, y), (x + 7, y), (x, y - 11)], fc=INK, ec=INK, zorder=8))
    line(ax, [x, x], [y - 11, y - 24], lw=1.0)
    ax.add_patch(Rectangle((x - 12, y - 48), 24, 24, fc="white", ec=INK, lw=1.1, zorder=8))
    text(ax, x, y - 36, lab, 11, ha="center", bold=True, zorder=9)


def rough(ax, x, y, val, up=True, dx=6):
    """표면 거칠기 기호 (√ 모양 삼각형 + 값)"""
    s = 1 if up else -1
    ax.add_patch(Polygon([(x, y), (x - 6, y - 11 * s), (x + 6, y - 11 * s)], fill=False, ec=INK, lw=0.9, zorder=8))
    line(ax, [x + 6, x + 16], [y - 11 * s, y - 24 * s], lw=0.9)
    text(ax, x + dx + 12, y - 30 * s, val, 9.5, ha="center")


def cutline(ax, x, y0, y1, lab):
    """단면 지시 (양 끝 화살표 + 문자)"""
    for y in (y0, y1):
        line(ax, [x, x], [y - 8, y + 8], lw=2.2)
        arrow(ax, x, y, x - 24, y, lw=1.2)
        text(ax, x - 40, y, lab, 12, ha="center", bold=True)


def iso(ax, items, x, y, w, h, title, el=28, az=-60):
    panel(ax, x, y, w, h, title, fc=True)
    s, c = cad.fit(items, el, az, w, h - 30, margin=0.10)
    image(ax, cad.raster(items, el, az, w, h - 30, s, c, ss=3, alpha_bg=True), x, y + 30, w, h - 30)


# ------------------------------------------------------------------ CAD_04
def heater_block(path):
    fig, ax = sheet()
    k = 320 / 76                      # px/mm
    X0, Y0 = 170, 95                  # 평면도 왼쪽 위
    cx, cy = X0 + 38 * k, Y0 + 38 * k
    P = lambda x, y: (cx + x * k, cy - y * k)
    ax.add_patch(Rectangle((X0, Y0), 76 * k, 76 * k, fill=False, ec=INK, lw=1.6))
    for sx in (-28, 28):
        for sy in (-28, 28):
            px, py = P(sx, sy)
            ax.add_patch(Circle((px, py), 2 * k, fill=False, ec=INK, lw=1.4))
            ax.add_patch(Circle((px, py), 1.65 * k, fill=False, ec=INK, lw=0.6))
    for sx in (-20, 20):                                    # 카트리지 구멍 (아래 면에서 깊이 70)
        a, b = P(sx - 4, -38), P(sx + 4, -38 + 70)
        hidden(ax, a[0], a[1], a[0], b[1]); hidden(ax, b[0], a[1], b[0], b[1])
        hidden(ax, a[0], b[1], (a[0] + b[0]) / 2, b[1] - 4 * k * 0.6); hidden(ax, b[0], b[1], (a[0] + b[0]) / 2, b[1] - 4 * k * 0.6)
        centerline(ax, P(sx, 0)[0], Y0 - 15, P(sx, 0)[0], Y0 + 76 * k + 15)
    a, b = P(-38, -0.6), P(-38 + 28, 0.6)                   # 열전대 구멍
    hidden(ax, a[0], a[1], b[0], a[1]); hidden(ax, a[0], b[1], b[0], b[1])
    a, b = P(-1, 0), P(1, 38)                               # 진공 유로
    hidden(ax, a[0], a[1], a[0], b[1]); hidden(ax, b[0], a[1], b[0], b[1])
    centerline(ax, X0 - 15, cy, X0 + 76 * k + 25, cy)
    centerline(ax, cx, Y0 - 15, cx, Y0 + 76 * k + 25)
    dim_h(ax, X0, X0 + 76 * k, Y0, 48, "76")
    dim_h(ax, P(-28, 0)[0], P(28, 0)[0], P(0, 28)[1], 74, "56")
    dim_v(ax, Y0, Y0 + 76 * k, X0, 126, "76")
    dim_v(ax, P(0, 28)[1], P(0, -28)[1], P(-28, 0)[0], 152, "56")
    px, py = P(28, -28)
    arrow(ax, 530, 440, px + 6, py + 6, lw=0.8); line(ax, [530, 640], [440, 440], lw=0.7)
    text(ax, 534, 428, "4-M4 깊이 8 (윗면)", 10)
    text(ax, cx, 470, "평면도", 12.5, ha="center", bold=True)
    # 정면도
    FY = 540
    F = lambda x, z: (cx + x * k, FY + (24 - z) * k)
    ax.add_patch(Rectangle((X0, FY), 76 * k, 24 * k, fill=False, ec=INK, lw=1.6))
    for sx in (-20, 20):
        ax.add_patch(Circle(F(sx, 12), 4 * k, fill=False, ec=INK, lw=1.4))
        centerline(ax, F(sx, 0)[0] - 26, F(0, 12)[1], F(sx, 0)[0] + 26, F(0, 12)[1])
        centerline(ax, F(sx, 0)[0], FY - 30, F(sx, 0)[0], FY + 24 * k + 5)
    for sx in (-28, 28):
        a, b = F(sx - 1.65, 24), F(sx + 1.65, 16)
        hidden(ax, a[0], a[1], a[0], b[1]); hidden(ax, b[0], a[1], b[0], b[1]); hidden(ax, a[0], b[1], b[0], b[1])
    a, b = F(-38, 6.6), F(-10, 5.4)
    hidden(ax, a[0], a[1], b[0], a[1]); hidden(ax, a[0], b[1], b[0], b[1])
    a, b = F(-1, 24), F(1, 0)
    hidden(ax, a[0], a[1], a[0], b[1] - 4 * k); hidden(ax, b[0], a[1], b[0], b[1] - 4 * k)
    centerline(ax, cx, FY - 8, cx, FY + 24 * k + 8)
    dim_h(ax, F(-20, 0)[0], F(20, 0)[0], FY, 517, "40")
    dim_v(ax, FY, FY + 24 * k, X0 + 76 * k, 520, "24", side="right")
    dim_v(ax, F(0, 12)[1], FY + 24 * k, X0, 145, "12")
    datum(ax, F(-30, 0)[0], FY, "A")
    rough(ax, F(26, 0)[0], FY, "Ra 0.8", dx=12)
    rough(ax, F(-8, 0)[0], FY + 24 * k, "Ra 0.4", up=False, dx=12)
    cutline(ax, F(20, 0)[0], FY - 16, FY + 24 * k + 16, "B")
    line(ax, [155, 155], [646, 700], lw=0.6); arrow(ax, 155, 700, 155, 646, lw=0.6)
    line(ax, [155, 170], [700, 700], lw=0.6)
    fcf(ax, 170, 690, [("flat", "0.005", None), ("par", "0.01", "A")])
    px, py = F(-28, 6)
    line(ax, [px, 320], [py, 770], lw=0.7); line(ax, [320, 470], [770, 770], lw=0.7)
    text(ax, 324, 760, "Ø1.2 깊이 28 (열전대 K형)", 10)
    text(ax, cx, 802, "정면도", 12.5, ha="center", bold=True)
    # 단면 B-B
    SX, SY = 600, 540
    hatch_rect(ax, SX, SY, 76 * k, 24 * k, pat="///", lw=1.6)
    bx0, bx1 = SX, SX + 70 * k
    ax.add_patch(Polygon([(bx0, SY + 8 * k), (bx1, SY + 8 * k), (bx1 + 2.4 * k, SY + 12 * k), (bx1, SY + 16 * k), (bx0, SY + 16 * k)],
                         fc="white", ec=INK, lw=1.4, zorder=3))
    centerline(ax, SX - 15, SY + 12 * k, SX + 76 * k + 10, SY + 12 * k)
    dim_h(ax, bx0, bx1, SY, 515, "70")
    dim_h(ax, SX, SX + 76 * k, SY + 24 * k, 674, "76")
    ax.texts[-1].set_position((SX + 38 * k, 692))
    text(ax, SX + 38 * k, 710, "단면 B-B", 12.5, ha="center", bold=True)
    arrow(ax, 945, 490, bx1 - 50, SY + 9 * k, lw=0.8); line(ax, [945, 1150], [490, 490], lw=0.7)
    text(ax, 948, 480, "2-Ø8 H7 (+0.015 / 0)  깊이 70", 10)
    text(ax, 948, 504, "리머 가공  Ra 0.8  ·  카트리지 히터 삽입", 9.5, color="#444444")
    # 등각
    items = [(cbox(0, 0, 0, 76, 76, 24), cad.C["cu"], None)]
    for sx in (-20, 20):
        items.append((cyl(sx, -38, 12, 4, -10, axis="y", n=28), cad.C["steel"], None))
    iso(ax, items, 1250, 48, 650, 400, "등각 투상 (카트리지 히터 삽입 상태)")
    notes(ax, 1250, 468, 650, 412, "주기", [
        "1.  재질  Cu C1100 (터프피치동)",
        "2.  표면처리  무전해 Ni 도금 3~5 µm  (카트리지 구멍 내면 마스킹)",
        "3.  일반 공차  KS B ISO 2768-m",
        "4.  지시 없는 모서리  C0.5",
        "5.  지시 없는 표면 거칠기  Ra 3.2",
        "6.  카트리지 히터  Ø8 × 70, 300 W × 2  (열전도 페이스트 도포)",
        "7.  진공 포트  M5 (윗면), 내부 유로 Ø2.0 → Ø1.0 (아랫면)",
        "8.  윗면 = 데이텀 A, 단열재(MACOR)와 체결"], gap=40)
    notes(ax, 600, 790, 650, 255, "열 설계 계산", [
        "승온 열량   1.24 kg × 0.385 J/g·K × 275 K = 131 kJ",
        "MACOR (t 10, Ø80) 통과 손실   q = kAΔT / t = 1.46 × 0.005 × 270 / 0.01 = 198 W",
        "순 가열 600 − 198 = 402 W   →   25 → 300 °C  약 5.4분 (복사 손실 제외)",
        "수랭 재킷 제거 열 198 W, 유량 1 L/min 기준 냉각수 온도 상승 약 2.8 K",
        "열팽창   ΔL = αLΔT = 17×10$^{-6}$ × 24 × 275 = 0.11 mm  →  가열 후 Z 원점 재설정"],
          size=10.5, gap=34)
    save(fig, path)


# ------------------------------------------------------------------ CAD_05
def bond_tool(path):
    fig, ax = sheet()
    k = 6.0
    X0, Y0 = 162, 102
    cx, cy = X0 + 28 * k, Y0 + 28 * k
    P = lambda x, y: (cx + x * k, cy - y * k)
    ax.add_patch(Rectangle((X0, Y0), 56 * k, 56 * k, fill=False, ec=INK, lw=1.6))
    for sx in (-22, 22):
        for sy in (-22, 22):
            px, py = P(sx, sy)
            ax.add_patch(Circle((px, py), 1.7 * k, fill=False, ec=INK, lw=1.4))
            ax.add_patch(Circle((px, py), 3.25 * k, fill=False, ec=INK, lw=0.8, ls=(0, (4, 3))))
            centerline(ax, px - 30, py, px + 30, py, lw=0.5); centerline(ax, px, py - 30, px, py + 30, lw=0.5)
    ax.add_patch(Circle((cx, cy), 0.5 * k, fill=False, ec=INK, lw=1.2))
    centerline(ax, X0 - 15, cy, X0 + 56 * k + 30, cy); centerline(ax, cx, Y0 - 15, cx, Y0 + 56 * k + 15)
    dim_h(ax, X0, X0 + 56 * k, Y0, 55, "56")
    dim_h(ax, P(-22, 0)[0], P(22, 0)[0], P(0, 22)[1], 81, "44")
    dim_v(ax, Y0, Y0 + 56 * k, X0, 118, "56")
    dim_v(ax, P(0, 22)[1], P(0, -22)[1], P(-22, 0)[0], 144, "44")
    arrow(ax, 535, 208, cx + 4, cy - 2, lw=0.8); line(ax, [535, 660], [208, 208], lw=0.7)
    text(ax, 538, 197, "Ø1.0 관통 (진공 흡착)", 10)
    px, py = P(22, -22)
    arrow(ax, 535, 455, px + 8, py + 8, lw=0.8); line(ax, [535, 800], [455, 455], lw=0.7)
    text(ax, 538, 444, "4-Ø3.4 관통, 아랫면 카운터보어 Ø6.5 깊이 3.4", 10)
    text(ax, cx, 493, "평면도  (체결면)", 12.5, ha="center", bold=True)
    # 단면 A-A
    SY = 590
    hatch_rect(ax, X0, SY, 56 * k, 12 * k, pat="////", lw=1.6)
    ax.add_patch(Rectangle((cx - 0.5 * k, SY), 1.0 * k, 12 * k, fc="white", ec=INK, lw=0.9, zorder=3))
    datum(ax, X0 + 10 * k, SY, "A")
    rough(ax, X0 + 42 * k, SY, "Ra 0.4", dx=14)
    rough(ax, X0 + 16 * k, SY + 12 * k, "Ra 0.05 (래핑)", up=False, dx=30)
    line(ax, [cx - 5 * k, cx + 5 * k], [SY + 12 * k + 6] * 2, lw=2.4)
    line(ax, [cx + 6 * k, cx + 10 * k], [SY + 12 * k + 6] * 2, lw=2.4, ls=(0, (2, 2)))
    arrow(ax, 535, 700, cx + 5 * k + 10, SY + 12 * k + 8, lw=0.8); line(ax, [535, 660], [700, 700], lw=0.7)
    text(ax, 538, 690, "흡착 영역 □10 (다이)", 10)
    dim_v(ax, SY, SY + 12 * k, X0, 130, "12")
    line(ax, [148, 148], [668, 725], lw=0.6); arrow(ax, 148, 725, 148, 668, lw=0.6); line(ax, [148, 162], [725, 725], lw=0.6)
    fcf(ax, 162, 714, [("flat", "0.001", None), ("par", "0.002", "A")])
    text(ax, cx, 780, "단면 A-A  (접합면 = 아랫면)", 12.5, ha="center", bold=True)
    # 단면 B-B
    BX = 602
    hatch_rect(ax, BX, SY, 56 * k, 12 * k, pat="////", lw=1.6)
    for hx in (-22, 22):
        x = BX + (28 + hx) * k
        ax.add_patch(Rectangle((x - 1.7 * k, SY), 3.4 * k, 12 * k, fc="white", ec=INK, lw=1.0, zorder=3))
        ax.add_patch(Rectangle((x - 3.25 * k, SY + (12 - 3.4) * k), 6.5 * k, 3.4 * k, fc="white", ec=INK, lw=1.0, zorder=4))
        centerline(ax, x, SY - 10, x, SY + 12 * k + 40, lw=0.5)
    dim_h(ax, BX + 6 * k, BX + 50 * k, SY, 561, "44")
    x = BX + 50 * k
    dim_h(ax, x - 3.25 * k, x + 3.25 * k, SY + 12 * k, 692, "Ø6.5"); ax.texts[-1].set_position((x, 712))
    dim_v(ax, SY + (12 - 3.4) * k, SY + 12 * k, BX + 56 * k, 963, "3.4", side="right")
    text(ax, BX + 28 * k, 780, "단면 B-B  (체결 구멍)", 12.5, ha="center", bold=True)
    # 등각 (아래에서 본 접합면)
    items = [(cbox(0, 0, 0, 56, 56, 12), cad.C["wc"], None),
             (cbox(0, 0, -0.8, 10, 10, 0.8), cad.C["si"], None)]
    iso(ax, items, 1250, 48, 650, 400, "등각 투상 (아래에서 본 접합면, 다이 흡착 상태)", el=-32, az=-60)
    notes(ax, 1250, 468, 650, 412, "주기", [
        "1.  재질  초경합금 WC-Co (K10 등급)",
        "2.  접합면  래핑 Ra 0.05, 평면도 0.001",
        "3.  다이 흡착  진공 Ø1.0, 흡착 영역 □10",
        "4.  일반 공차  KS B ISO 2768-f",
        "5.  지시 없는 모서리  C0.3",
        "6.  체결  M3 육각 구멍붙이 볼트 4개, 히터 블록 아랫면에",
        "7.  윗면 = 데이텀 A, 히터 블록과 면 접촉 (열전달 경로)",
        "8.  교체형 소모품, 다이 크기별 별도 제작"], gap=40)
    notes(ax, 600, 812, 650, 233, "설계 근거", [
        "가압 0.69 MPa × 다이 10 × 10 mm = 69 N  (Liu 조건)",
        "평행도 0.002 / 56 mm  →  다이 10 mm 구간 높이차 0.36 µm 이하, 나머지는 짐벌이 보정",
        "WC 선정  열팽창 5.5 ppm/K (Si 2.6, Cu 17), 영률 약 600 GPa → 가압 시 휨 최소",
        "열팽창  ΔL = 5.5×10$^{-6}$ × 12 × 275 = 0.018 mm  (히터 블록 0.11 mm 의 1/6)",
        "진공 유로는 히터 블록 Ø1.0 과 동축 정렬, 체결면 평면도로 누설 억제"], size=10.5, gap=31)
    save(fig, path)


if __name__ == "__main__":
    import os, sys
    os.makedirs(OUT, exist_ok=True)
    w = sys.argv[1:] or ["4", "5"]
    if "4" in w: heater_block(f"{OUT}/CAD_04_부품도_히터블록.png")
    if "5" in w: bond_tool(f"{OUT}/CAD_05_부품도_본딩툴.png")
