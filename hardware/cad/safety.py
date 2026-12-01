import os
"""CAD_06 안전 설계: 안전 장치 배치 등각도 · 위험원 대책표 · 인터록 로직"""
import numpy as np
from matplotlib.patches import Rectangle, Circle, FancyBboxPatch
import cad
from r3d import cbox, cyl
from sheet import sheet, save, text, line, notes, panel, image, balloon, arrow, INK

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "drawings")
RED = "#c62828"
YEL = (0.93, 0.74, 0.12)


def safety_items():
    it, an = [], {}

    def add(g, col, s=None, p=None):
        it.append((g, col, None))
        if s:
            an[s] = np.array(p, float)
    fr = (0.22, 0.23, 0.26)
    X, Yf, Yb, Z = 400, -300, 290, 820
    for x in (-X, X):                                   # S1 프레임 기둥 · 보
        for y in (Yf, Yb):
            add(cbox(x, y, 0, 16, 16, Z), fr)
        add(cbox(x, (Yf + Yb) / 2, Z - 16, 16, Yb - Yf, 16), fr)
    for y in (Yf, Yb):
        add(cbox(0, y, Z - 16, 2 * X, 16, 16), fr)
    add(cbox(-X - 6, Yf + 60, 520, 14, 24, 40), YEL, "S1", (-X - 12, Yf + 60, 540))   # 도어 인터록
    add(cbox(-X - 7, Yf + 60, 532, 6, 10, 16), (0.85, 0.15, 0.12))
    for sx in (-330, 330):                              # S2 비상정지
        add(cyl(sx, -300, -40, 16, -8, axis="y", n=24), YEL)
        add(cyl(sx, -308, -40, 11, -10, axis="y", n=24), (0.85, 0.12, 0.10), "S2" if sx < 0 else None, (sx, -318, -40))
    sl = [(0.15, 0.6, 0.2), (0.95, 0.75, 0.1), (0.85, 0.15, 0.12)]   # S3 신호등
    add(cyl(260, 90, 640, 6, 20, n=16), (0.2, 0.2, 0.22))
    for i, c in enumerate(sl):
        add(cyl(260, 90, 660 + i * 16, 12, 16, n=24), c, "S3" if i == 2 else None, (260, 80, 700))
    lev, _ = cad.head_levels()
    hz = [l for l in lev if l[0] == 15][0][5]
    add(cbox(cad.HX + 42, cad.HY - 30, hz + 6, 10, 14, 10), YEL, "S4", (cad.HX + 47, cad.HY - 30, hz + 11))
    add(cbox(cad.HX + 40, cad.HY + 150, cad.LID_Z + 8, 14, 14, 6), (0.85, 0.15, 0.12), "S5", (cad.HX + 40, cad.HY + 150, cad.LID_Z + 14))
    for z in (360, 545):                                # S6 Z 리밋
        add(cbox(78, 12, z, 12, 10, 14), YEL, "S6" if z > 400 else None, (84, 7, z + 7))
    add(cyl(cad.HX + 190, cad.HY - 120, 240, 9, 26, axis="x", n=20), (0.85, 0.15, 0.12), "S7", (cad.HX + 216, cad.HY - 120, 240))
    add(cbox(300, -235, 0, 110, 70, 4), (0.55, 0.68, 0.85), "S8", (300, -235, 4))          # S8 드립 트레이
    add(cyl(300, -235, 4, 6, 18, n=16), (0.85, 0.15, 0.12))
    add(cbox(432, 30, 140, 50, 200, 230), (0.13, 0.13, 0.14), "S9", (458, 0, 270))         # S9 전기함
    add(cbox(458, -10, 250, 2, 50, 40), YEL)
    return it, an


ROWS = [("S1", "가동부 접근", "알루미늄 프레임 + PC 커버\n도어 인터록 스위치", "도어 열림 → Z축 정지(STO)\n· 히터 차단"),
        ("S2", "비상 상황", "비상정지 버튼 2개 (전면 좌·우)\n자기유지형, 수동 리셋", "전 동력 차단\n리셋 후 재기동"),
        ("S3", "상태 인지", "3색 신호등 + 부저", "녹 대기 · 황 가열/진공\n적 이상"),
        ("S4", "히터 과열 · 화재", "열전대 2중 측정\n+ 바이메탈 서모스탯 하드와이어 차단", "320 °C 차단\n(최대 사용 300 °C)"),
        ("S5", "화상", "고온부 경고등, 뚜껑 경고 라벨", "표면 60 °C 이상 점등"),
        ("S6", "끼임 · 과하중", "소프트·하드 리밋, 브레이크 모터\n로드셀 과부하 정지", "180 N 초과 정지\n(FS 200 N 의 90 %)"),
        ("S7", "진공 · 과압", "릴리프 밸브, 압력 스위치 인터록\nN$_2$ 벤트 후 개방", "대기압 복귀 전\n개방 금지"),
        ("S8", "냉각 실패 · 누수", "냉각수 유량 스위치\n드립 트레이 누수 센서", "1 L/min 미만 →\n히터 차단"),
        ("S9", "감전", "누전차단기, 보호접지\n히터 SSR + 접촉기 이중 차단", "감도 30 mA")]


def safety_sheet(path):
    fig, ax = sheet()
    PX, PY, PW, PH = 40, 40, 1060, 790
    panel(ax, PX, PY, PW, PH, "안전 장치 배치  ·  커버 패널(PC)은 프레임만 도시", fc=True)
    it, _ = cad.build()
    si, an = safety_items()
    items = it + si
    el, az = 22, -55
    s, c = cad.fit(items, el, az, PW, PH - 30, margin=0.05)
    image(ax, cad.raster(items, el, az, PW, PH - 30, s, c, ss=2, alpha_bg=True), PX, PY + 30, PW, PH - 30)
    pj = cad.projector(el, az, PW, PH - 30, s, c)
    pos = {"S1": (73, 110), "S4": (73, 445), "S2": (73, 780), "S3": (1065, 110), "S6": (1065, 243),
           "S5": (1065, 377), "S7": (1065, 511), "S9": (1065, 645), "S8": (1065, 779)}
    for k, (bx, by) in pos.items():
        px, py = pj(an[k])[0] + (PX, PY + 30)
        line(ax, [bx, px], [by, py], lw=0.9, color=RED)
        ax.plot([px], [py], "o", ms=4.5, color=RED, zorder=5)
        balloon(ax, bx, by, k, r=18, size=10.5, color="white", fc=RED, tc="white")
    # 대책표
    x0, y0 = 1130, 40
    cols = [("No.", 50), ("위험원", 130), ("설계 대책", 310), ("설정값 · 동작", 280)]
    rh, hh = 58, 30
    W = sum(w for _, w in cols)
    ax.add_patch(Rectangle((x0, y0), W, hh, fc="#e9ebee", ec="none"))
    ax.add_patch(Rectangle((x0, y0), W, hh + rh * len(ROWS), fill=False, ec=INK, lw=1.6))
    line(ax, [x0, x0 + W], [y0 + hh] * 2, lw=1.2)
    xx = x0
    for j, (t, w) in enumerate(cols):
        text(ax, xx + w / 2, y0 + hh / 2, t, 11, ha="center", bold=True)
        if j:
            line(ax, [xx, xx], [y0, y0 + hh + rh * len(ROWS)], lw=0.6)
        xx += w
    for i, r in enumerate(ROWS):
        yc = y0 + hh + rh * (i + 0.5)
        if i:
            line(ax, [x0, x0 + W], [y0 + hh + rh * i] * 2, lw=0.4, color="#777777")
        balloon(ax, x0 + 25, yc, r[0], r=14, size=9, color=RED, fc=RED, tc="white")
        text(ax, x0 + 58, yc, r[1], 10.5, bold=True)
        for j, xo in ((2, 50 + 130), (3, 50 + 130 + 310)):
            ls = r[j].split("\n")
            for q, l in enumerate(ls):
                text(ax, x0 + xo + 8, yc + (q - (len(ls) - 1) / 2) * 17, l, 10)
    notes(ax, 1130, 610, 770, 270, "교육용 운영 · 참고 기준", [
        "가열 · 진공 중 도어 잠금, 2인 1조 운전, 실습 전 안전 체크리스트",
        "공정 가시화  챔버 석영 뷰포트로 가열 · 가압 중 접합 관찰",
        "참고 규격  ISO 13849-1 · IEC 60204-1 · ISO 13857"], size=11, gap=30)
    # 인터록 로직
    ax.add_patch(Rectangle((40, 847), 1060, 203, fill=False, ec=INK, lw=1.0))
    text(ax, 56, 866, "인터록 로직", 13, bold=True)
    ins = ["도어 열림  (S1)", "비상정지  (S2)", "과열 320 °C  (S4)", "유량 저하 · 누수  (S8)", "과하중 180 N  (S6)"]
    outs = ["히터 전원 차단 (SSR + 접촉기)", "Z축 정지 (STO) · 브레이크", "스테이지 정지", "적색등 · 부저  (S3)", "이벤트 로그 기록"]
    hub = (560, 948)
    ax.add_patch(FancyBboxPatch((456, 912), 208, 72, boxstyle="round,pad=0,rounding_size=6", fc="#263238", ec="#263238"))
    text(ax, 560, 936, "안전 릴레이", 12, ha="center", bold=True, color="white")
    text(ax, 560, 960, "하드와이어 · PLC 감시", 9.5, ha="center", color="#cfd8dc")
    for i, s in enumerate(ins):
        y = 901 + i * 31
        ax.add_patch(Rectangle((70, y - 11), 230, 23, fc="#fdecea", ec=RED, lw=1.0))
        text(ax, 82, y, s, 10)
        arrow(ax, 302, y, 450, hub[1], lw=0.8)
    for i, s in enumerate(outs):
        y = 901 + i * 31
        ax.add_patch(Rectangle((792, y - 11), 290, 23, fc="#eceff1", ec="#78909c", lw=1.0))
        text(ax, 805, y, s, 10)
        arrow(ax, 670, hub[1], 788, y, lw=0.8)
    save(fig, path)


if __name__ == "__main__":
    import os
    os.makedirs(OUT, exist_ok=True)
    safety_sheet(f"{OUT}/CAD_06_안전설계.png")
