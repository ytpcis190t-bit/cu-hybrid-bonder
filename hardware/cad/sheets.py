import os
"""CAD_01 렌더링 조립도 · CAD_02 3면도 · CAD_03 단면도 A-A"""
import numpy as np
from matplotlib.patches import Rectangle, Circle, Polygon
import cad
from sheet import (sheet, save, text, line, centerline, dim_h, dim_v, leader, notes, table,
                   panel, image, hatch_rect, balloon, arrow, INK)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "drawings")


# ------------------------------------------------------------------ CAD_01
def sheet_render(path):
    fig, ax = sheet()
    PX, PY, PW, PH = 140, 45, 1060, 990
    panel(ax, PX, PY, PW, PH, "등각 투상  ·  음영 + 모서리 표시", fc=True)
    it, an = cad.build()
    el, az = 22, -55
    s, c = cad.fit(it, el, az, PW, PH - 30, margin=0.05)
    img = cad.raster(it, el, az, PW, PH - 30, s, c, ss=2, alpha_bg=True)
    image(ax, img, PX, PY + 30, PW, PH - 30)
    pj = cad.projector(el, az, PW, PH - 30, s, c)
    left = [10, 11, 12, 13, 14, 15, 16, 5, 6, 7, 4, 3, 1, 2]
    right = [(9, 110), (8, 400), (17, 690), (18, 980)]
    for i, no in enumerate(left):
        bx, by = 80, 110 + i * 67
        px, py = pj(an[no])[0] + (PX, PY + 30)
        line(ax, [bx + 16, px], [by, py], lw=0.7)
        ax.plot([px], [py], "o", ms=3.4, color=INK, zorder=5)
        balloon(ax, bx, by, no)
    for no, by in right:
        bx = 1245
        px, py = pj(an[no])[0] + (PX, PY + 30)
        line(ax, [bx - 16, px], [by, py], lw=0.7)
        ax.plot([px], [py], "o", ms=3.4, color=INK, zorder=5)
        balloon(ax, bx, by, no)
    # 좌표축 표시
    o = np.array([210, 972.0])
    for v, lab, col in (((0, 0, 1), "Z", "#2b5fb3"), ((0, 1, 0), "Y", "#2e8b3a"), ((1, 0, 0), "X", "#c0392b")):
        p = cad.projector(el, az, 0, 0, 1, (0, 0))(np.array(v) * 38)[0]
        e = o + p
        arrow(ax, o[0], o[1], e[0], e[1], lw=1.2, color=col)
        text(ax, e[0] + (8 if lab != "Z" else 0), e[1] - (10 if lab == "Z" else -6), lab, 10, ha="center", color=col, bold=True)
    rows = [[str(n), a, b, str(q)] for n, a, b, q in cad.BOM]
    table(ax, 1290, 40, [("No.", 50), ("품명", 200), ("재질 · 규격", 300), ("수량", 60)], rows,
          aligns=["center", "left", "left", "center"])
    notes(ax, 1290, 575, 610, 305, "설계 조건  (Liu et al., 2015 기준)", [
        "접합 온도 150 ~ 250 °C   ·   히터 최대 300 °C",
        "가압 0.69 MPa  →  다이 10 × 10 mm 기준 69 N",
        "로드셀 200 N FS 선정  (여유 약 3배)",
        "진공 10$^{-3}$ Torr 챔버 안에서 접합",
        "Z 스트로크 65 mm   ·   상·하 2시야 정렬 카메라",
        "투입 표면 거칠기 목표  Rq ≤ 3.2 nm  (CMP 후)",
        "진공 실링(벨로우즈)과 배선은 도시 생략"], gap=30.5)
    save(fig, path)


# ------------------------------------------------------------------ CAD_02
S = 0.54


def _view(ax, it, el, az, ox, oy, W=640, H=620, cz=0.0, cx=0.0):
    """월드 원점이 시트 (ox, oy) 에 오도록 선도를 그린다.
    cx, cz: 화면 가로·세로 투영 좌표에서 이미지 중심으로 삼을 값"""
    img = cad.raster(it, el, az, W, H, S, (cx, cz), mode="line", ss=2, alpha_bg=True, ncos=0.90, zthr=6)
    x0 = ox + cx * S - W / 2
    y0 = oy - cz * S - H / 2
    image(ax, img, x0, y0, W, H)


def sheet_ortho(path):
    fig, ax = sheet()
    it, an = cad.build()
    BX, BZ = 360, 877          # 정면도: 월드 x=0, z=0
    TY = 229.5                 # 평면도: 월드 y=0 의 시트 높이
    SX = 910                   # 우측면도: 월드 y=0
    _view(ax, it, 0, -90, BX, BZ, cz=330)
    _view(ax, it, 90, -90, BX, TY + 0, W=520, H=420)
    _view(ax, it, 0, 0, SX, BZ, W=420, cz=330)
    zy = lambda z: BZ - z * S
    xx = lambda x: BX + x * S
    # 중심선
    centerline(ax, xx(cad.HX), zy(790), xx(cad.HX), zy(150))
    centerline(ax, SX + cad.HY * S, zy(790), SX + cad.HY * S, zy(150))
    ty = lambda y: TY - y * S
    centerline(ax, xx(-150), ty(cad.HY), xx(150), ty(cad.HY))
    centerline(ax, xx(0), ty(150), xx(0), ty(-250))
    # 치수
    dim_h(ax, xx(-400), xx(400), zy(-140), 983, "800", ext=4)
    ax.texts[-1].set_position((BX, 1003))
    dim_h(ax, SX - 300 * S, SX + 300 * S, zy(-140), 983, "600", ext=4)
    ax.texts[-1].set_position((SX, 1003))
    dim_v(ax, zy(759), zy(-140), xx(-30), 112, "899", side="left")
    dim_h(ax, xx(-340), xx(340), zy(640), 505, "680  (칼럼 중심 간격)")
    ax.texts[-1].set_position((xx(-340) + 4, 492)); ax.texts[-1].set_ha("left")
    dim_v(ax, zy(181.8), zy(0), xx(400), 595, "182", side="right")
    dim_h(ax, xx(-190), xx(190), ty(300) + 0, 49, "380  (챔버)")
    p = (xx(55), ty(cad.HY - 58))
    line(ax, [p[0], 600], [p[1], 300], lw=0.7)
    line(ax, [600, 690], [300, 300], lw=0.7)
    text(ax, 602, 289, "진공 척 Ø164", 10.5)
    for x, y, s in ((360, 423, "평면도"), (360, 1033, "정면도  (챔버 앞판 절개)"), (910, 1033, "우측면도")):
        text(ax, x, y, s, 12.5, ha="center", bold=True)
    # 참고 등각도
    panel(ax, 1250, 48, 600, 470, "등각 투상 (참고)", fc=True)
    s, c = cad.fit(it, 22, -55, 600, 440, margin=0.05)
    image(ax, cad.raster(it, 22, -55, 600, 440, s, c, ss=2, alpha_bg=True), 1250, 72, 600, 440)
    notes(ax, 1250, 545, 650, 330, "주요 치수", [
        "외형  800 × 600 × 899  (방진 마운트 포함)",
        "갠트리 칼럼 중심 간격  680",
        "웨이퍼 면 높이  182  (정반 윗면 기준)",
        "Z 스트로크  65   ·   헤드 적층 높이  103",
        "진공 챔버 내부  360 × 360 × 117",
        "진공 척  Ø164   ·   본딩 툴  □56",
        "치수 단위 mm, 공차는 초안 단계로 미기입"], gap=33)
    save(fig, path)


# ------------------------------------------------------------------ CAD_03
K = 2.4
CXs = 560


def sheet_section(path):
    fig, ax = sheet()
    Y = lambda z: 886 - (z - 145) * K
    X = lambda x: CXs + x * K
    text(ax, 70, 52, "단면  A - A", 17, bold=True)
    text(ax, 70, 88, "척 · 헤드 중심축을 지나는 XZ 단면, 앞에서 본 모습  (챔버 벽 일부 생략)", 10.5, color="#333333")

    def blk(hw, z0, z1, pat="///", fc="white"):
        hatch_rect(ax, X(-hw), Y(z1), 2 * hw * K, (z1 - z0) * K, pat=pat, fc=fc)

    def brk(x, y0, y1):        # 파단선
        line(ax, [x, x - 6, x + 4, x], [y0 - 4, (y0 + y1) / 2 - 3, (y0 + y1) / 2 + 3, y1 + 4], lw=0.9)

    # 하부
    blk(95, 115, 145)                                  # θ 스테이지
    hatch_rect(ax, 248, Y(153), 624, 8 * K, pat="////")  # 챔버 바닥
    brk(248, Y(153), Y(145)); brk(872, Y(153), Y(145))
    blk(85, 153, 171)                                  # 하부 히터
    for x in (-65, -35, 35, 65):
        ax.add_patch(Circle((X(x), Y(162)), 7, fc="white", ec=INK, lw=1, hatch="xxxx", zorder=3))
    blk(82, 171, 181, pat="xx")                        # 척
    for x in (-40, 0, 40):
        line(ax, [X(x)] * 2, [Y(171) - 2, Y(181) + 1], lw=1.4, color="white")
        line(ax, [X(x) - 1.5] * 2, [Y(171), Y(181)], lw=0.6); line(ax, [X(x) + 1.5] * 2, [Y(171), Y(181)], lw=0.6)
    ax.add_patch(Rectangle((X(-75), Y(181.8)), 150 * K, 0.8 * K + 1, fc="#bbbbbb", ec=INK, lw=0.8, zorder=3))
    # 뚜껑
    hatch_rect(ax, 248, Y(278), X(-60) - 248, 8 * K, pat="////")
    hatch_rect(ax, X(60), Y(278), 872 - X(60), 8 * K, pat="////")
    brk(248, Y(278), Y(270)); brk(872, Y(278), Y(270))
    # 헤드
    lev, _ = cad.head_levels()
    z = {no: (zz, zz + h) for no, _, _, h, _, zz in lev}
    zd = lev[0][5]
    ax.add_patch(Rectangle((X(-28), Y(zd + 0.8)), 56 * K, 0.8 * K + 1, fc="#bbbbbb", ec=INK, lw=0.8, zorder=3))
    blk(28, *z[16], pat="//////")
    blk(38, *z[15])
    for x in (-20, 20):
        ax.add_patch(Circle((X(x), Y(z[15][0] + 12)), 9, fc="white", ec=INK, lw=1, hatch="xxxx", zorder=3))
    ax.add_patch(Rectangle((X(-38), Y(z[15][0] + 4.5)), 28 * K, 1.2 * K, fc="white", ec=INK, lw=0.7, zorder=3))
    blk(40, *z[14], pat="..")
    blk(42, *z[13])
    for x in (-22, 22):
        ax.add_patch(Rectangle((X(x) - 19, Y(z[13][0] + 12)), 38, 8 * K, fc="white", ec=INK, lw=0.8, zorder=3))
    for sx in (-1, 1):
        ax.add_patch(Rectangle((X(sx * 42) if sx > 0 else X(-42) - 14 * K, Y(z[13][0] + 10)), 14 * K, 4 * K,
                               fc="white", ec=INK, lw=0.8, hatch="....", zorder=3))
    blk(40, *z[12], pat="\\\\")
    blk(30, *z[11], pat="\\\\\\")
    ax.add_patch(Rectangle((X(-16), Y(z[11][0] + 16)), 32 * K, 10 * K, fc="white", ec=INK, lw=0.8, zorder=3))
    blk(60, z[11][1], z[11][1] + 30)
    # 진공 유로 (툴 · 히터 중심)
    for dx in (-1.2, 1.2):
        line(ax, [CXs + dx] * 2, [Y(zd + 0.8), Y(z[15][0] + 12)], lw=0.7)
    ax.add_patch(Rectangle((CXs - 1.2, Y(z[15][0] + 12)), 2.4, (z[15][0] + 12 - zd - 0.8) * K, fc="white", ec="none", zorder=4))
    centerline(ax, CXs, 280, CXs, 975)
    # 치수 사슬
    chain = [(z[11][1] + 30, z[11][1], "30"), (z[11][1], z[11][0], "22"), (z[12][1], z[12][0], "18"),
             (z[13][1], z[13][0], "16"), (z[14][1], z[14][0], "10"), (z[15][1], z[15][0], "24"),
             (z[16][1], zd, "12"), (zd, 181.8, "65  (스트로크)"), (181, 171, "10"), (171, 153, "18"), (153, 145, "8")]
    for a, b, lab in chain:
        dim_v(ax, Y(a), Y(b), 230, 200, lab, size=10, side="left", ext=30)
    # 지시선
    labels = [(X(60), Y(365), "Z축 암  (Al 6061)"), (X(30), Y(338), "로드셀  200 N FS"),
              (X(40), Y(318), "짐벌 레벨링 유닛"), (X(42), Y(301), "냉각 재킷  (Cu · 수랭 유로)"),
              (X(40), Y(288), "단열재  MACOR  t 10"), (X(38), Y(266), "상부 히터 블록  (Cu · 카트리지 2)"),
              (X(28), Y(250), "본딩 툴  WC  ·  진공 흡착 Ø1.0"), (X(5), Y(246.8), "다이  10 × 10"),
              (872, Y(274), "챔버 뚜껑  SUS304"), (X(75), Y(181.8), "웨이퍼"),
              (X(82), Y(176), "하부 진공 척  Al$_2$O$_3$  Ø164"), (X(85), Y(162), "하부 히터 플레이트  (시스 히터)"),
              (872, Y(149), "챔버 바닥  (진공 10$^{-3}$ Torr)"), (X(95), Y(130), "θ 스테이지")]
    for i, (px, py, lab) in enumerate(labels):
        ty = 294 + i * 50.4
        ax.plot([px], [py], "o", ms=3.2, color=INK, zorder=6)
        line(ax, [px, 925], [py, ty], lw=0.7)
        line(ax, [925, 945], [ty, ty], lw=0.7)
        text(ax, 950, ty, lab, 10.5)
    # 위치도
    text(ax, 1300, 55, "위치도  (평면)", 11.5, bold=True)
    ax.add_patch(Rectangle((1395, 55), 400, 300, fill=False, ec=INK, lw=1.0))
    ax.add_patch(Rectangle((1500, 140), 190, 190, fill=False, ec=INK, lw=0.9))
    ax.add_patch(Circle((1595, 235), 41, fill=False, ec=INK, lw=0.9))
    for x in (1405, 1745):
        ax.add_patch(Rectangle((x, 130), 40, 60, fill=False, ec=INK, lw=0.9))
    centerline(ax, 1370, 235, 1820, 235, lw=0.9)
    for x in (1370, 1820):
        arrow(ax, x, 237, x, 207, lw=1.3)
        text(ax, x, 186, "A", 12.5, ha="center", bold=True)
    notes(ax, 1290, 420, 610, 455, "단면 설계 포인트", [
        "히터 → MACOR 단열재 → 수랭 재킷 순으로 열을 끊어",
        "    로드셀이 받는 열을 줄임",
        "짐벌로 툴과 척의 평행도를 맞춰 접합면 전체에 균일 가압",
        "가압 0.69 MPa × 다이 10 × 10 mm = 69 N",
        "    →  로드셀 200 N FS  (여유 약 3배)",
        "툴 중심 진공 홀 Ø1.0 으로 다이 흡착,",
        "    척 진공 홈로 웨이퍼 고정",
        "접합은 진공 10$^{-3}$ Torr 챔버 안에서 진행  (Liu 조건)",
        "스트로크 65 mm 하강 시에도 암 아랫면이 뚜껑 위에 남도록 배치",
        "진공 실링(벨로우즈) 상세는 생략"], gap=37)
    save(fig, path)


if __name__ == "__main__":
    import os, sys
    os.makedirs(OUT, exist_ok=True)
    which = sys.argv[1:] or ["1", "2", "3"]
    if "1" in which: sheet_render(f"{OUT}/CAD_01_렌더링_조립도.png")
    if "2" in which: sheet_ortho(f"{OUT}/CAD_02_3면도.png")
    if "3" in which: sheet_section(f"{OUT}/CAD_03_단면도_A-A.png")
