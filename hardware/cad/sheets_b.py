import os
"""Rev.B 재모델링 도면: CAD_08 조립도 · CAD_09 3면도 · CAD_10 헤드 적층 · 간섭 해석 그림 2장"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import cad, revb
from sheet import (sheet, save, text, line, centerline, dim_h, dim_v, leader, notes, table,
                   panel, image, balloon, arrow, INK)
import matplotlib.pyplot as plt

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "drawings")
CHK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checks")
RED = (0.86, 0.16, 0.14)


def iso(parts, W, H, el=22, az=-52, cut=True, hl=(), margin=0.05, scale=None, center=None):
    it, an = revb.items(parts, cutaway=cut)
    if hl:
        it = [(g, RED if any(n == no for n in hl) else c, no) for g, c, no in it]
    if scale is None:
        scale, center = cad.fit(it, el, az, W, H, margin=margin)
    img = cad.raster(it, el, az, W, H, scale, center, ss=2, alpha_bg=True)
    return img, an, cad.projector(el, az, W, H, scale, center), scale, center


# ------------------------------------------------------------------ CAD_08
def cad08(path):
    fig, ax = sheet()
    PX, PY, PW, PH = 40, 40, 1180, 1000
    panel(ax, PX, PY, PW, PH, "Rev.B 최종 치수 재모델링  ·  등각 투상 (챔버 앞벽·뚜껑 앞쪽 절개)", fc=True)
    parts = revb.model("final")
    img, an, pj, s, c = iso(parts, PW, PH - 30)
    image(ax, img, PX, PY + 30, PW, PH - 30)
    left = [12, 11, 10, 13, 14, 15, 16, 17, 18, 19, 9, 8, 7, 5, 4, 3]
    right = [24, 22, 20, 21, 23, 6, 2, 1]
    for i, no in enumerate(left):
        bx, by = 75, 120 + i * 56
        px, py = pj(an[no])[0] + (PX, PY + 30)
        line(ax, [bx + 15, px], [by, py], lw=0.6)
        ax.plot([px], [py], "o", ms=3, color=INK, zorder=5)
        balloon(ax, bx, by, no, r=15, size=10.5)
    for i, no in enumerate(right):
        bx, by = 1180, 120 + i * 110
        px, py = pj(an[no])[0] + (PX, PY + 30)
        line(ax, [bx - 15, px], [by, py], lw=0.6)
        ax.plot([px], [py], "o", ms=3, color=INK, zorder=5)
        balloon(ax, bx, by, no, r=15, size=10.5)
    rows = [[str(n), a, b, str(q)] for n, a, b, q in revb.BOM_B]
    table(ax, 1240, 40, [("No.", 44), ("품명", 170), ("재질 · 규격", 380), ("수량", 46)], rows, rh=25.5,
          head_h=26, size=9.6, aligns=["center", "left", "left", "center"])
    notes(ax, 1240, 715, 640, 325, "재모델링 기준  (중간 제출본 12~17쪽 치수)", [
        "외형 590 × 540 × 980 mm  (방진 마운트 바닥 ~ 서보 윗면)",
        "칼럼 중심 470 mm · 빔은 헤드 중심 후방 100 mm",
        "웨이퍼 윗면 182 mm · Z 스트로크 65 mm · 헤드 적층 64 mm",
        "챔버 내부 300 × 300 × 117 · 척 Ø164 (150 mm 웨이퍼)",
        "간섭 검사: 78개 부품 · 5개 자세에서 겹침 0 건",
        "배선 · 진공 배관 · 안전 커버는 도시 생략"], size=10.5, gap=40)
    save(fig, path)


# ------------------------------------------------------------------ CAD_09 3면도
def cad09(path):
    fig, ax = sheet()
    parts = revb.model("final")
    it, _ = revb.items(parts, cutaway=False)
    S = 0.78
    views = [("정면도", 0, -90, (60, 60, 600, 900)), ("우측면도", 0, 0, (700, 60, 560, 900)),
             ("평면도", 90, -90, (1300, 60, 580, 560))]
    P = {}
    for name, el, az, (x, y, w, h) in views:
        d, r, u = cad._basis(el, az) if hasattr(cad, "_basis") else (None, None, None)
        P3 = np.vstack([np.vstack(g) for g, _, _ in it])
        from zbuf import _basis
        d, r, u = _basis(el, az)
        cx = ((P3 @ r).max() + (P3 @ r).min()) / 2
        cy = ((P3 @ u).max() + (P3 @ u).min()) / 2
        img = cad.raster(it, el, az, w, h, S, (cx, cy), mode="line", ss=2, ncos=0.9, zthr=6, alpha_bg=True)
        image(ax, img, x, y, w, h)
        pj = cad.projector(el, az, w, h, S, (cx, cy), off=(x, y))
        P[name] = pj
        text(ax, x + w / 2, y + h + 25, name, 12, ha="center", bold=True)
    f = P["정면도"]
    p = lambda v, X, Y, Z: f(np.array([X, Y, Z]))[0]
    # 정면도 치수
    a, b = p(None, -295, -270, -100), p(None, 295, -270, -100)
    dim_h(ax, a[0], b[0], a[1], a[1] + 40, "590")
    t = p(None, 0, 0, 880)
    dim_v(ax, a[1], t[1], a[0], a[0] - 40, "980")
    c1, c2 = p(None, -235, 0, 650), p(None, 235, 0, 650)
    dim_h(ax, c1[0], c2[0], c1[1], c1[1] - 30, "470 (칼럼 중심)", size=10)
    g0, w0 = p(None, 0, 0, 0), p(None, 0, 0, 182)
    dim_v(ax, g0[1], w0[1], b[0], b[0] + 45, "182 (웨이퍼 윗면)", size=10, side="right")
    # 측면도
    f = P["우측면도"]
    a, b = f(np.array([295, -270, -100]))[0], f(np.array([295, 270, -100]))[0]
    dim_h(ax, a[0], b[0], a[1], a[1] + 40, "540")
    h0, h1 = f(np.array([0, -60, 880]))[0], f(np.array([0, 40, 880]))[0]
    dim_h(ax, h0[0], h1[0], h0[1] - 6, h0[1] - 40, "100 (헤드 중심 – 빔 중심)", size=10)
    # 평면도
    f = P["평면도"]
    c0, c1 = f(np.array([-165, -60, 300]))[0], f(np.array([165, -60, 300]))[0]
    dim_h(ax, c0[0], c1[0], c0[1] + 205, c0[1] + 230, "330 (챔버)", size=10)
    notes(ax, 1300, 700, 580, 330, "주요 치수 (mm)", [
        "외형 590 × 540 × 980  →  KPI 풋프린트 ≤ 600 충족",
        "칼럼 SS400 □100 · 중심 470 · 거싯 보강",
        "챔버 외곽 330 · 내부 300 × 300 × 117",
        "웨이퍼 윗면 182 · 다이 대기 247 · 스트로크 65",
        "벨로즈 자유장 98 → 접합 시 33 (압축비 0.34)",
        "단위 mm · 일반 공차 KS B ISO 2768-m"], size=10.5, gap=40)
    save(fig, path)


# ------------------------------------------------------------------ CAD_10 헤드 적층
def cad10(path):
    fig, ax = sheet()
    PX, PY, PW, PH = 40, 40, 900, 1000
    panel(ax, PX, PY, PW, PH, "헤드 적층 분해도  (아래부터 다이 → 로드셀, 64 mm)", fc=True)
    parts = [p for p in revb.model("final") if p.grp == "z" and p.name not in ("Z 캐리지",)]
    # 분해: 아래에서 위로 간격 벌리기
    order = ["다이 8×8", "WC 본딩 툴", "AlN 펄스 히터", "MACOR 단열 홀더", "수랭 재킷", "짐벌 레벨링",
             "로드셀 100 N", "헤드 축", "헤드 암"]
    ex = []
    for p in parts:
        k = order.index(p.name) if p.name in order else 0
        q = revb.Part(p.no, p.name, p.kind, p.p, p.col, p.grp)
        if hasattr(p, "chamfer"):
            q.chamfer = p.chamfer
        pp = list(q.p); pp[2] += k * 22; q.p = tuple(pp)
        ex.append(q)
    img, an, pj, s, c = iso(ex, PW, PH - 30, el=18, az=-50, cut=False, margin=0.12)
    image(ax, img, PX, PY + 30, PW, PH - 30)
    labels = {0: "다이 8×8×0.8 (Si)", 19: "WC 본딩 툴 12×12×5", 18: "AlN 펄스 히터 30×30×4 · 1 kW", 17: "MACOR 홀더 50×50×15 · Ti 핀 Ø3",
              16: "수랭 재킷 50×50×12 · C5", 15: "짐벌 Ø50×14 (잠금)", 14: "로드셀 100 N Ø50×14", 13: "헤드 축 SUS Ø20"}
    for i, (no, lab) in enumerate(labels.items()):
        px, py = pj(an[no])[0] + (PX, PY + 30)
        tx, ty = PX + PW - 300, py
        line(ax, [px, tx - 8], [py, ty], lw=0.6)
        ax.plot([px], [py], "o", ms=3, color=INK, zorder=5)
        text(ax, tx, ty, lab, 10.5)
    rows = [[nm, f"{h:g}", f"{z0:.1f} ~ {z1:.1f}"] for nm, h, z0, z1 in revb.head_stack_table()]
    rows.append(["합계", "64", "247.8 ~ 311.8"])
    table(ax, 980, 60, [("부품 (아래 → 위)", 260), ("두께", 90), ("높이 z (대기 위치)", 250)], rows, rh=30, size=10.5,
          aligns=["left", "center", "center"])
    notes(ax, 980, 330, 900, 380, "적층 · 실링 설계 요점", [
        "하중 경로: 서보 → 볼스크루 → 캐리지 → 헤드 암 → 헤드 축 → 로드셀 → … → 툴",
        "열 차단: AlN 400 °C → MACOR t15 → 수랭 재킷 (로드셀 약 30 °C, 중간 12~14쪽)",
        "진공 실링: 용접 벨로즈 ID 74 / OD 96, 뚜껑 윗면 ~ 헤드 암 아랫면",
        "벨로즈 길이 98 mm (대기) → 33 mm (접합, 스트로크 65 mm)",
        "재킷 모서리 C5 → 벨로즈 안쪽과 최소 틈 1.6 → 5.0 mm",
        "Ti 핀 Ø3 H7/g6 : 400 °C 최소 틈 2.8 µm (SUS 핀은 −6.7 µm 고착)"], size=10.5, gap=50)
    notes(ax, 980, 740, 900, 290, "검증 연결", [
        "간섭 해석: 5개 자세 · 78개 부품 겹침 0 건 (간섭 해석 ①)",
        "동작 간섭: 카메라 삽입 시 다이–카메라 틈 22.5 mm → 하강 금지 인터록",
        "열변형: 적층 Z 팽창 35 µm (250 °C) → 하중 루프 보상 (중간 19·24쪽)"], size=10.5, gap=50)
    save(fig, path)


# ------------------------------------------------------------------ 간섭 해석 그림
def if01(path):
    R = json.load(open(os.path.join(CHK, "interference.json")))
    fig, ax = sheet()
    W2, H2 = 900, 560
    hlv0 = [11, 13, 14, 5, 7]
    st = dict(dz=65)
    for k, (rev, title, hl) in enumerate([("v0", "재모델링 1차안  ·  접합 자세 (Z −65 mm)", hlv0),
                                         ("final", "수정안  ·  접합 자세 (Z −65 mm)", ())]):
        x = 40 + k * 940
        panel(ax, x, 40, W2, H2 + 30, title, fc=True)
        parts = revb.model(rev, **st)
        img, an, pj, s, c = iso(parts, W2, H2, el=20, az=-58, hl=hl if rev == "v0" else (), margin=0.02)
        # 확대: Z 축 주변
        it, _ = revb.items(parts, cutaway=True)
        if rev == "v0":
            bad = {"챔버 뚜껑", "헤드 암", "Z 캐리지", "레일 플레이트", "용접 벨로즈", "볼스크루"}
            vis = [p for p in parts if not p.cut]
            it = [(g, RED if p.name in bad else cc, no) for (g, cc, no), p in zip(it, vis)]
        sc = 2.3
        ctr = cad._basis if False else None
        from zbuf import _basis
        d, r, u = _basis(20, -58)
        cpt = np.array([0, -60, 300.0])
        img = cad.raster(it, 20, -58, W2, H2, sc, (cpt @ r, cpt @ u), ss=2, alpha_bg=True)
        image(ax, img, x, 70, W2, H2)
    rows = [["Z축 레일 플레이트 ↔ 벨로즈", "20,530 mm³", "하단을 포크형으로 가공 (가운데 100 mm 개방)", "틈 10.3 mm"],
            ["볼스크루 ↔ 로드셀", "775 mm³", "볼스크루 하단 300 → 380 mm", "틈 12.2 mm (벨로즈)"],
            ["헤드 암 · 캐리지 ↔ 챔버 뚜껑 (접합 자세)", "33,104 mm³", "헤드 축 연장: 암 하면 318 → 370 mm", "틈 33 mm"],
            ["벨로즈 압축 길이", "필요 −19 mm", "자유장 46 → 98 mm (압축비 0.34)", "33 mm ≥ 최소 20"],
            ["진공 피드스루 ↔ 챔버 바닥 (XY ±10)", "3,362 mm³", "바닥 구멍 64 → 90 mm 각", "틈 5.0 mm"],
            ["수랭 재킷 ↔ 벨로즈 안쪽 (틈 부족)", "틈 1.6 mm", "재킷 모서리 C5 면취", "틈 5.0 mm"]]
    table(ax, 40, 670, [("항목 (1차안에서 발견)", 470), ("1차안", 190), ("수정", 680), ("수정안 결과", 470)], rows,
          rh=40, head_h=34, size=11.5, aligns=["left", "center", "left", "center"])
    text(ax, 40, 1030, "검사 방법: CadQuery 솔리드 78개, 경계 상자가 겹치는 쌍만 불리언 교집합 부피 계산 (≥ 1 mm³ = 간섭) · "
         "자세 5개 (대기/카메라 삽입/접합/접합+XY ±10 mm) · 최소 틈은 OCC BRepExtrema 거리", 10.5, color="#444")
    save(fig, path)


def if02(path):
    R = json.load(open(os.path.join(CHK, "interference.json")))
    from sheet import FAMILY
    sw = R["sweep"]
    dz = np.array([r["dz"] for r in sw])
    gap = 22.5 - dz
    blen_f = np.array([r["final"]["bellows_len"] for r in sw])
    blen_0 = np.array([r["v0"]["bellows_len"] for r in sw])
    arm_f = np.array([r["final"]["arm_lid"] for r in sw])
    fig, axs = plt.subplots(1, 2, figsize=(19.2, 7.6), dpi=100)
    a = axs[0]
    a.axvspan(12.5, 65, color="#fbeee0", lw=0, zorder=0)
    a.axhspan(-45, 0, color="#f6d5d1", lw=0, zorder=1)
    a.plot(dz, gap, color="#092958", lw=3, label="다이 아랫면 – 카메라 윗면 틈 (카메라 삽입 시)")
    a.axhline(10, color="#16A6C2", ls="--", lw=2)
    a.text(1, 11.5, "안전 여유 10 mm", color="#16A6C2", fontsize=15)
    a.text(40, -30, "충돌 (22.5 mm 이후)", color="#b0362b", fontsize=16, ha="center")
    a.text(38, 16, "카메라 미격납 시\nZ 하강 금지 구간", color="#9a5a12", fontsize=15, ha="center")
    a.set_xlim(0, 65); a.set_ylim(-45, 30)
    a.set_xlabel("Z 하강량 (mm)", fontsize=15); a.set_ylabel("틈 (mm)", fontsize=15)
    a.set_title("① 카메라 삽입 상태에서 헤드 하강", fontsize=18, loc="left")
    a.tick_params(labelsize=13); a.grid(alpha=0.3)
    b = axs[1]
    b.axhspan(-25, 20, color="#f6d5d1", lw=0)
    b.plot(dz, blen_0, color="#b0362b", lw=2.5, ls="--", label="1차안: 벨로즈 길이 (자유장 46)")
    b.plot(dz, blen_f, color="#092958", lw=3, label="수정안: 벨로즈 길이 (자유장 98)")
    b.text(33, -14, "최소 압축장 20 mm 미만 = 불가", color="#b0362b", fontsize=15, ha="center")
    b.set_xlim(0, 65); b.set_ylim(-25, 105)
    b.set_xlabel("Z 하강량 (mm)", fontsize=15); b.set_ylabel("길이 · 틈 (mm)", fontsize=15)
    b.set_title("② 진공 벨로즈 압축 길이", fontsize=18, loc="left")
    b.legend(fontsize=13, loc="upper right", frameon=False); b.tick_params(labelsize=13); b.grid(alpha=0.3)
    for x in axs:
        for sp in ("top", "right"):
            x.spines[sp].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    cad08(os.path.join(OUT, "CAD_08_RevB_조립도.png"))
    cad09(os.path.join(OUT, "CAD_09_RevB_3면도.png"))
    cad10(os.path.join(OUT, "CAD_10_헤드적층.png"))
    if01(os.path.join(OUT, "IF_01_정적간섭.png"))
    if02(os.path.join(OUT, "IF_02_동작간섭.png"))
    print("ok")
