import os
"""CAD_07 비전 · 제어: 2시야 정렬 광학계 단면 개념도, 제어 블록, 정렬 오차 버짓"""
from matplotlib.patches import Rectangle, Circle, Ellipse, FancyBboxPatch
from sheet import sheet, save, text, line, notes, hatch_rect, arrow, dim_v, INK

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "drawings")
BLUE, GREEN, PURP, REDC, ORG = "#1f5fa8", "#2e8b57", "#7b2fa0", "#c62828", "#d4a017"

BUDGET = [("카메라 측정  (0.69 µm/px, NCC 1/10 px)", "서브픽셀 매칭", "0.10"),
          ("상·하 시야 정합 잔차", "도트 그리드 캘리브레이션 후", "0.30"),
          ("XY 스테이지 반복 정밀도", "리니어 엔코더 0.1 µm", "0.30"),
          ("θ 스테이지  (0.001°, 다이 반폭 5 mm)", "17 µrad × 5 mm", "0.10"),
          ("Z 하강 중 횡방향 진직도  (65 mm)", "LM 가이드 + 매핑 보정", "0.40"),
          ("열 드리프트", "예열 후 안정화 상태", "0.30"),
          ("아베 오차", "측정점-구동축 오프셋 최소화", "0.20"),
          ("가압 시 미끄럼", "짐벌 레벨링 후", "0.30")]


def _box(ax, x, y, w, h, s, fc="#eef1f5", ec="#5f6b78", size=10.5, color=INK):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=5", fc=fc, ec=ec, lw=1.1))
    ls = s.split("\n")
    for i, l in enumerate(ls):
        text(ax, x + w / 2, y + h / 2 + (i - (len(ls) - 1) / 2) * 17, l, size, ha="center", color=color)


def optics(ax):
    text(ax, 50, 55, "2시야 정렬 광학계  (단면 개념도)", 14, bold=True)
    hatch_rect(ax, 120, 118, 240, 52, pat="////")
    ax.add_patch(Rectangle((205, 170), 70, 8, fc="#7f8a99", ec=INK, lw=0.8))
    text(ax, 370, 140, "본딩 툴 + 다이 (상부)", 11)
    text(ax, 252, 187, "피듀셜 마크", 10, color=BLUE)
    hatch_rect(ax, 80, 641, 340, 50, pat="xx")
    ax.add_patch(Rectangle((95, 633), 310, 8, fc="#7f8a99", ec=INK, lw=0.8))
    text(ax, 430, 667, "웨이퍼 + 진공 척 (하부)", 11)
    text(ax, 252, 613, "피듀셜 마크", 10, color=GREEN)
    ax.add_patch(Rectangle((200, 335), 600, 140, fill=False, ec=INK, lw=1.8))
    for y in (335, 475):
        ax.add_patch(Rectangle((224, y - 3), 32, 6, fc="#cfe0f3", ec=INK, lw=0.8))
    for y, c in ((370, BLUE), (440, GREEN)):
        line(ax, [240, 690], [y, y], lw=1.6, color=c, ls=(0, (6, 4)))
        line(ax, [222, 258], [y - 18 if y == 370 else y + 18, y + 18 if y == 370 else y - 18], lw=3.0)
        for x in (360, 470):
            ax.add_patch(Ellipse((x, y), 13, 36, fc="#e8f1fb", ec="#3f6fa3", lw=1.1))
        line(ax, [588, 612], [y + 12, y - 12], lw=2.0, color="#555555")
    line(ax, [240, 240], [178, 370], lw=1.6, color=BLUE, ls=(0, (6, 4)))
    line(ax, [240, 240], [440, 633], lw=1.6, color=GREEN, ls=(0, (6, 4)))
    line(ax, [232, 248], [178, 178], lw=1.4, color=BLUE); line(ax, [240, 240], [170, 186], lw=1.4, color=BLUE)
    line(ax, [232, 248], [633, 633], lw=1.4, color=GREEN); line(ax, [240, 240], [625, 641], lw=1.4, color=GREEN)
    _box(ax, 690, 350, 100, 40, "CAM-U  다이", fc="#263238", ec="#263238", color="white")
    _box(ax, 690, 420, 100, 40, "CAM-L  기판", fc="#263238", ec="#263238", color="white")
    for y0, y1 in ((288, 360), (522, 450)):
        ax.add_patch(Rectangle((588, min(y0, 520) - 10 if y0 < 400 else y0 - 10), 24, 20, fc="#fff3c4", ec=INK, lw=0.8))
        arrow(ax, 600, y0 + (10 if y0 < 400 else -10), 600, y1, lw=1.2, color=ORG)
    text(ax, 620, 280, "동축 조명 (LED + 하프 미러)", 11)
    text(ax, 360, 312, "텔레센트릭 렌즈 5×", 11)
    text(ax, 268, 404, "45° 미러 ×2", 10.5)
    dim_v(ax, 178, 335, 300, 320, "WD 22.5", size=11, side="right", ext=8)
    dim_v(ax, 475, 633, 300, 320, "WD 22.5", size=11, side="right", ext=8)
    dim_v(ax, 178, 633, 200, 112, "", size=11)
    text(ax, 104, 398, "65", 11, ha="right"); text(ax, 104, 412, "Z 스트로크", 11, ha="right")
    dim_v(ax, 335, 475, 800, 830, "20", size=11, side="right")
    arrow(ax, 840, 520, 880, 520, lw=1.0); arrow(ax, 840, 520, 800, 520, lw=1.0)
    text(ax, 840, 540, "후퇴", 10.5, ha="center")
    text(ax, 430, 554, "프로브 하우징 (정렬 후 X 방향 후퇴)", 10.5, color="#444444")
    notes(ax, 40, 720, 860, 150, "광학 사양 (팀 설계값)", [
        "센서 3.45 µm 픽셀  ·  배율 5×  →  0.69 µm/px,  시야 약 1.7 × 1.4 mm",
        "텔레센트릭이라 작동 거리가 조금 변해도 배율 일정 → 상·하 마크를 같은 척도로 측정"], size=11, gap=30)


def control(ax):
    text(ax, 930, 55, "제어 구성  (PID 주기 10 ms)", 14, bold=True)
    xs = [990, 1138, 1286, 1434, 1582, 1730]
    rows = [("정렬", BLUE, 98, ["CAM-U / L", "NCC 매칭\n서브픽셀", "아핀 보정\npx → µm", "Δx · Δy · Δθ", "모션\n컨트롤러", "XYθ\n스테이지"],
             "재촬영 · 리니어 엔코더 되먹임 → 허용 범위 안이면 본딩 허용", 0),
            ("하중", PURP, 238, ["목표 69 N", None, "PID", "Z 서보\n400 W", "헤드", "로드셀\n200 N"],
             "로드셀 되먹임 · 180 N 초과 정지", 1),
            ("온도", REDC, 378, ["목표\n150–250 °C", None, "PID", "SSR", "카트리지\n300 W × 2", "열전대\nK형 × 2"],
             "열전대 되먹임 · 320 °C 하드와이어 차단", 1)]
    for name, col, y, boxes, fb, has_sum in rows:
        text(ax, 948, y + 26, name, 13, ha="center", bold=True, color=col)
        for i, b in enumerate(boxes):
            if b is None:
                ax.add_patch(Circle((xs[i] + 64, y + 26), 20, fc="white", ec=INK, lw=1.1))
                text(ax, xs[i] + 64, y + 26, "Σ", 13, ha="center")
                continue
            _box(ax, xs[i], y, 128, 52, b)
        for i in range(5):
            x0 = xs[i] + (128 if boxes[i] is not None else 84)
            x1 = xs[i + 1] + (0 if boxes[i + 1] is not None else 44)
            arrow(ax, x0, y + 26, x1 - 2, y + 26, lw=1.0)
        if has_sum:
            arrow(ax, 1118, y + 26, 1180, y + 26, lw=1.0)
            tgt = (xs[1] + 64, y + 46)
        else:
            tgt = (xs[0] + 64, y + 52)
        line(ax, [xs[5] + 64] * 2, [y + 52, y + 74], lw=1.2, color=col)
        line(ax, [xs[5] + 64, tgt[0]], [y + 74, y + 74], lw=1.2, color=col)
        arrow(ax, tgt[0], y + 74, tgt[0], tgt[1] + 2, lw=1.2, color=col)
        text(ax, (xs[5] + 64 + tgt[0]) / 2, y + 84, fb, 9.5, ha="center", color=col)
    text(ax, 935, 507, "상위 제어  PC 시퀀스 (OpenCV) + PLC  ·  공정 로그 저장  ·  안전 릴레이 인터록 연동", 10.5, color="#444444")


def budget(ax):
    text(ax, 930, 551, "정렬 오차 버짓  (팀 설계 배분값, 단위 µm)", 13, bold=True)
    x0, y0 = 930, 566
    cols = [420, 380, 170]
    W = sum(cols); rh = 27
    ax.add_patch(Rectangle((x0, y0), W, rh, fc="#e9ebee", ec="none"))
    for j, (t, w) in enumerate(zip(["오차 요인", "근거 · 조건", "배분"], cols)):
        text(ax, x0 + sum(cols[:j]) + w / 2, y0 + rh / 2, t, 11, ha="center", bold=True)
    for i, (a, b, c) in enumerate(BUDGET):
        yc = y0 + rh * (i + 1.5)
        text(ax, x0 + 8, yc, a, 10.5); text(ax, x0 + cols[0] + 8, yc, b, 10.5, color="#444444")
        text(ax, x0 + W - 10, yc, c, 10.5, ha="right")
        line(ax, [x0, x0 + W], [y0 + rh * (i + 1)] * 2, lw=0.4, color="#888888")
    yt = y0 + rh * 9
    ax.add_patch(Rectangle((x0, yt), W, rh + 6, fc="#e3eefb", ec="none"))
    text(ax, x0 + 8, yt + 16, "합계  RSS 0.76 µm  <  ±1 µm  충족", 11.5, bold=True, color=BLUE)
    text(ax, x0 + cols[0] + 8, yt + 16, "단순 합 2.00 µm → 접합 후 오버레이 측정으로 보정", 10.5)
    ax.add_patch(Rectangle((x0, y0), W, rh * 9 + rh + 6, fill=False, ec=INK, lw=1.6))
    line(ax, [x0, x0 + W], [y0 + rh] * 2, lw=1.2)
    for j in (1, 2):
        line(ax, [x0 + sum(cols[:j])] * 2, [y0, yt], lw=0.6)


def vision_sheet(path):
    fig, ax = sheet()
    optics(ax)
    control(ax)
    budget(ax)
    notes(ax, 40, 893, 1840, 150, "검증 계획", [
        "정렬 반복성: 같은 마크를 30회 반복 정렬해 3σ 측정  →  배분값과 비교",
        "피듀셜 마크 Ø50 µm 십자, 다이 대각 2곳  →  두 점으로 Δθ 산출"], size=11, gap=30)
    save(fig, path)


if __name__ == "__main__":
    import os
    os.makedirs(OUT, exist_ok=True)
    vision_sheet(f"{OUT}/CAD_07_비전제어.png")
