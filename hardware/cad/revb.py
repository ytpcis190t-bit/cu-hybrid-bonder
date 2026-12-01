"""Cu-Cu 하이브리드 본더 Rev.B 최종 치수 3D 모델 (기말 재모델링).

치수 근거는 중간 제출본 12~17쪽(조립도·3면도·단면도·부품도·DFA)이다.
- 외형 590 × 540 × 980 mm (서보 포함, 방진 마운트 바닥 기준)
- 칼럼 100 × 100 각관, 중심 간격 470 mm, 빔은 헤드 중심보다 후방 100 mm
- 챔버 SUS304 외곽 330, 내부 300 × 300 × 117, 척 Ø164, 웨이퍼 윗면 182 (정반 윗면 기준)
- 헤드 적층 64 mm: WC 툴 5 → AlN 4 → MACOR 15 → 수랭 재킷 12 → 짐벌 14 → 로드셀 14
- Z 스트로크 65 = 작동거리 22.5 × 2 + 카메라 20

부품은 상자(box) · 원기둥(cyl) · 관(tube) 원시 형상으로 정의한다. 같은 목록으로
(1) 음영·선도 래스터 (cad.raster), (2) CadQuery 솔리드 · STEP · 간섭 부피 계산을 만든다.

좌표: 정반 윗면 z = 0, 장비 중심 x = 0, 앞쪽이 −y. 단위 mm.
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import cad                                            # noqa: E402
from r3d import cbox, cyl                             # noqa: E402

C = dict(cad.C)
C.update(aln=(0.86, 0.84, 0.76), ti=(0.62, 0.63, 0.66), red=(0.78, 0.16, 0.14),
         amber=(0.95, 0.66, 0.12), green=(0.20, 0.62, 0.32), bellow=(0.80, 0.81, 0.83))

HX, HY = 0.0, -60.0          # 척 · 헤드 중심
WAFER_TOP = 182.0
STROKE = 65.0
DIE_T = 0.8
STACK = [("WC 본딩 툴", "box", 12, 5, "wc"), ("AlN 펄스 히터", "box", 30, 4, "aln"),
         ("MACOR 단열 홀더", "box", 50, 15, "macor"), ("수랭 재킷", "box", 50, 12, "cu"),
         ("짐벌 레벨링", "cyl", 25, 14, "dark"), ("로드셀 100 N", "cyl", 25, 14, "steel")]
LID_TOP = 272.0              # 챔버 뚜껑 윗면 (내부 높이 117 + 바닥·뚜껑 15)

REV = dict(final=dict(arm_bottom=370.0, post=158.0, floor_hole=45.0, jacket_chamfer=5.0, fork=True, screw0=380.0),
           v0=dict(arm_bottom=318.0, post=158.0, floor_hole=32.0, jacket_chamfer=0.0, fork=False, screw0=300.0))

BOM_B = [
    (1, "방진 마운트", "고무 Ø60 · fn 8 Hz", 4), (2, "베이스 정반", "화강암 590×540×70", 1),
    (3, "XY 스테이지", "Al 6061 · 엔코더 0.05 µm · ±10 mm", 1), (4, "θ 스테이지", "±5° · 흑색 아노다이징", 1),
    (5, "진공 피드스루", "용접 벨로즈 · 척 축 관통", 1), (6, "챔버 지지 기둥", "SUS304 24×24", 4),
    (7, "진공 챔버", "SUS304 · 내부 300×300×117", 1), (8, "척 히터 플레이트", "Cu · 시스 히터 · SSR", 1),
    (9, "정전 척 (ESC)", "Al$_2$O$_3$ Ø164 · 150 mm 웨이퍼", 1), (10, "칼럼 · 빔", "SS400 각관 100×100 · 거싯", 1),
    (11, "Z축 유닛", "LM 가이드 · 볼스크루 Ø12 C5", 1), (12, "Z축 서보", "AC 200 W · STO", 1),
    (13, "헤드 축 · 벨로즈", "SUS Ø20 · 용접 벨로즈 ID 74", 1), (14, "로드셀", "100 N FS · 24-bit", 1),
    (15, "짐벌 레벨링", "구면 시트 · 잠금", 1), (16, "수랭 재킷", "Cu · 모서리 C5", 1),
    (17, "MACOR 홀더", "t15 · Ti 핀 Ø3 H7/g6", 1), (18, "AlN 펄스 히터", "1 kW · 48 V DC", 1),
    (19, "WC 본딩 툴", "12×12×5 · 평면도 1 µm", 1), (20, "2시야 정렬 카메라", "두께 20 · 슬라이드 격납", 1),
    (21, "석영 뷰포트", "Ø50 t6 + PC 커버", 1), (22, "진공 포트 · 밸브", "KF40 · 게이트 밸브", 1),
    (23, "가스 MFC", "N$_2$/H$_2$ 4 %", 1), (24, "신호등 · 비상정지", "3색 + 부저 · E-stop 2", 1),
]


class Part:
    def __init__(self, no, name, kind, p, col, grp="static", cut=False, allow=()):
        self.no, self.name, self.kind, self.p, self.col = no, name, kind, p, col
        self.grp, self.cut, self.allow = grp, cut, set(allow)

    def moved(self, dz=0.0, dx=0.0, cam=0.0):
        p = list(self.p)
        if self.grp == "z":
            p[2] -= dz
        elif self.grp == "cam":
            p[0] -= cam
        elif self.grp == "xy":
            p[0] += dx
        q = Part(self.no, self.name, self.kind, tuple(p), self.col, self.grp, self.cut, self.allow)
        return q

    def bbox(self):
        k, p = self.kind, self.p
        if k == "box":
            cx, cy, z, w, d, h = p
            return np.array([cx - w / 2, cy - d / 2, z]), np.array([cx + w / 2, cy + d / 2, z + h])
        cx, cy, cz, r, h, axis = p[:6]
        lo, hi = np.array([cx - r, cy - r, cz - r], float), np.array([cx + r, cy + r, cz + r], float)
        i = "xyz".index(axis)
        lo[i], hi[i] = (min(p[i], p[i] + h), max(p[i], p[i] + h))
        return lo, hi


def model(rev="final", dz=0.0, cam_in=False, dx=0.0):
    """부품 목록. dz: Z 하강량(0~65), cam_in: 카메라 삽입, dx: XY 스테이지 X 이동"""
    R = REV[rev]
    P = []

    def add(*a, **k):
        P.append(Part(*a, **k))

    # 1 마운트 · 2 정반
    for sx in (-1, 1):
        for sy in (-1, 1):
            add(1, "방진 마운트", "cyl", (sx * 240, sy * 215, -100, 30, 30, "z"), "rubber")
    add(2, "베이스 정반", "box", (0, 0, -70, 590, 540, 70), "granite")
    # 3 XY · 4 θ · 5 피드스루 (XY 이동 그룹)
    add(3, "X 스테이지", "box", (HX, HY, 0, 260, 260, 35), "alu", "xy")
    add(3, "Y 스테이지", "box", (HX, HY, 35, 240, 240, 35), "alu2", "xy")
    add(3, "X 모터", "cyl", (-130, HY, 20.5, 20, -60, "x"), "motor", "xy")
    add(3, "Y 모터", "cyl", (60, HY - 120, 55.0, 20, -60, "y"), "motor", "xy")
    add(4, "θ 스테이지", "cyl", (HX, HY, 70, 100, 30, "z"), "black", "xy")
    add(5, "진공 피드스루", "cyl", (HX, HY, 100, 30, 40, "z"), "bellow", "xy")
    # 6 지지 기둥 · 7 챔버
    q = R["post"]
    for sx in (-1, 1):
        for sy in (-1, 1):
            add(6, "챔버 지지 기둥", "box", (sx * q, HY + sy * q, 0, 24, 24, 125), "sus")
    fh = R["floor_hole"]
    W2, Y0, Y1 = 165.0, HY - 165, HY + 165
    # 바닥판 (가운데 피드스루 구멍 2fh × 2fh)
    add(7, "챔버 바닥", "box", (HX, (Y0 + HY - fh) / 2, 125, 330, (HY - fh) - Y0, 15), "sus")
    add(7, "챔버 바닥", "box", (HX, (HY + fh + Y1) / 2, 125, 330, Y1 - (HY + fh), 15), "sus")
    add(7, "챔버 바닥", "box", ((-W2 + -fh) / 2, HY, 125, W2 - fh, 2 * fh, 15), "sus")
    add(7, "챔버 바닥", "box", ((W2 + fh) / 2, HY, 125, W2 - fh, 2 * fh, 15), "sus")
    # 벽 (z 140~257), 앞벽은 절개 도시
    add(7, "챔버 앞벽", "box", (HX, Y0 + 7.5, 140, 330, 15, 117), "sus", cut=True)
    add(7, "챔버 뒷벽", "box", (HX, Y1 - 7.5, 140, 330, 15, 117), "sus")
    add(7, "챔버 왼벽", "box", (-W2 + 7.5, HY, 140, 15, 300, 117), "sus")
    # 오른벽: 카메라 슬롯 (y HY±30, z 195~235)
    add(7, "챔버 오른벽", "box", (W2 - 7.5, (Y0 + 15 + HY - 30) / 2, 140, 15, (HY - 30) - (Y0 + 15), 117), "sus")
    add(7, "챔버 오른벽", "box", (W2 - 7.5, (HY + 30 + Y1 - 15) / 2, 140, 15, (Y1 - 15) - (HY + 30), 117), "sus")
    add(7, "챔버 오른벽", "box", (W2 - 7.5, HY, 140, 15, 60, 55), "sus")
    add(7, "챔버 오른벽", "box", (W2 - 7.5, HY, 235, 15, 60, 22), "sus")
    # 뚜껑 (z 257~272, 헤드 통과 구멍 76 × 76)
    o = 38.0
    add(7, "챔버 뚜껑", "box", (HX, (Y0 + HY - o) / 2, 257, 330, (HY - o) - Y0, 15), "sus", cut=True)
    add(7, "챔버 뚜껑", "box", (HX, (HY + o + Y1) / 2, 257, 330, Y1 - (HY + o), 15), "sus")
    add(7, "챔버 뚜껑", "box", ((-W2 - o) / 2, HY, 257, W2 - o, 2 * o, 15), "sus")
    add(7, "챔버 뚜껑", "box", ((W2 + o) / 2, HY, 257, W2 - o, 2 * o, 15), "sus")
    # 8 척 히터 · 9 ESC · 웨이퍼 (XY 그룹: 축이 피드스루를 통과해 함께 움직임)
    add(8, "척 축", "cyl", (HX, HY, 140, 22, 10, "z"), "steel", "xy")
    add(8, "단열 링", "cyl", (HX, HY, 150, 85, 7, "z"), "cer", "xy")
    add(8, "척 히터 플레이트", "cyl", (HX, HY, 157, 85, 12.2, "z"), "cu", "xy")
    add(9, "정전 척 (ESC)", "cyl", (HX, HY, 169.2, 82, 12, "z"), "cer", "xy")
    add(9, "웨이퍼 150 mm", "cyl", (HX, HY, 181.2, 75, 0.8, "z"), "si", "xy")
    # 10 칼럼 · 빔 · 거싯
    for sx in (-1, 1):
        add(10, "칼럼", "box", (sx * 235, 40, 0, 100, 100, 650), "alu")
        add(10, "거싯", "box", (sx * 160, 40, 590, 50, 12, 60), "alu2")
    add(10, "빔", "box", (0, 40, 650, 570, 100, 100), "alu")
    # 11 Z축 유닛
    if R["fork"]:      # 하단을 포크형으로 가공: 가운데 100 mm 를 비워 벨로즈가 지나가게 한다
        add(11, "레일 플레이트", "box", (0, -20, 400, 200, 20, 360), "alu2")
        for sx in (-75, 75):
            add(11, "레일 플레이트", "box", (sx, -20, 290, 50, 20, 110), "alu2")
        rx = 70
    else:
        add(11, "레일 플레이트", "box", (0, -20, 290, 200, 20, 470), "alu2")
        rx = 55
    for sx in (-rx, rx):
        add(11, "LM 레일", "box", (sx, -36, 300, 15, 12, 450), "steel")
    s0 = R["screw0"]
    add(11, "볼스크루", "cyl", (0, -36, s0, 6, 760 - s0, "z"), "steel")
    za = R["arm_bottom"]
    add(11, "Z 캐리지", "box", (0, -52, za + 15, 140, 20, 120), "dark", "z")
    add(11, "헤드 암", "box", (0, -76, za, 100, 68, 15), "alu2", "z")
    # 12 서보
    add(12, "커플링 하우징", "cyl", (0, -36, 760, 18, 20, "z"), "steel")
    add(12, "Z축 서보 200 W", "box", (0, -36, 780, 60, 60, 100), "motor")
    # 13 헤드 축 · 벨로즈 · 헤드 적층 (Z 그룹)
    z = WAFER_TOP + STROKE
    add(0, "다이 8×8", "box", (HX, HY, z, 8, 8, DIE_T), "si", "z")
    z += DIE_T
    names = {"WC 본딩 툴": 19, "AlN 펄스 히터": 18, "MACOR 단열 홀더": 17, "수랭 재킷": 16,
             "짐벌 레벨링": 15, "로드셀 100 N": 14}
    for nm, kind, s, h, col in STACK:
        if kind == "box":
            add(names[nm], nm, "box", (HX, HY, z, s, s, h), col, "z")
        else:
            add(names[nm], nm, "cyl", (HX, HY, z, s, h, "z"), col, "z")
        z += h
    stack_top = z
    add(13, "헤드 축", "cyl", (HX, HY, stack_top, 10, za - stack_top, "z"), "sus", "z")
    # 벨로즈: 뚜껑 윗면 ~ 헤드 암 아랫면 (길이는 Z 위치에 따라 변함)
    blen = (za - dz) - LID_TOP
    add(13, "용접 벨로즈", "tube", (HX, HY, LID_TOP, 48, max(blen, 1.0), "z", 37), "bellow", "bel")
    P[-1].length = blen                  # 실제 필요 길이 (최소 압축장 20 mm 미만이면 불가)
    # Ti 핀 (MACOR 관통, 표시용)
    # 20 카메라 (격납: x = 215 / 삽입: x = 0)
    add(20, "카메라 격납부", "box", (W2 + 50, HY, 195, 100, 70, 5), "alu2")
    add(20, "카메라 격납부", "box", (W2 + 50, HY, 230, 100, 70, 5), "alu2")
    add(20, "카메라 격납부", "box", (W2 + 50, HY - 32.5, 200, 100, 5, 30), "alu2")
    add(20, "카메라 격납부", "box", (W2 + 50, HY + 32.5, 200, 100, 5, 30), "alu2")
    add(20, "카메라 격납부", "box", (W2 + 102.5, HY, 195, 5, 70, 40), "alu2")
    cz = WAFER_TOP + 22.5
    add(20, "2시야 카메라", "box", (215.0, HY, cz, 60, 40, 20), "black", "cam")
    add(20, "카메라 로드", "cyl", (245.0, HY, cz + 10, 4, 20, "x"), "steel", "cam")
    # 21 뷰포트 · 22 진공 포트 · 23 MFC · 24 신호등 · 비상정지
    add(21, "석영 뷰포트", "cyl", (HX, Y0, 205, 25, -6, "y"), "quartz")
    add(22, "KF40 포트", "cyl", (HX, Y1, 205, 22, 40, "y"), "sus")
    add(22, "게이트 밸브 · 펌프", "box", (HX, Y1 + 75, 150, 90, 70, 90), "black")
    add(23, "가스 MFC", "box", (-195, HY - 80, 150, 40, 40, 50), "black")
    add(23, "가스 라인", "cyl", (-W2, HY - 80, 175, 4, -10, "x"), "steel")
    for i, col in enumerate(("red", "amber", "green")):
        add(24, "신호등", "cyl", (-235, 40, 750 + i * 22, 12, 22, "z"), col)
    for sx in (-1, 1):
        add(24, "비상정지", "box", (sx * 250, -245, 0, 44, 36, 36), "amber")
        add(24, "비상정지", "cyl", (sx * 250, -245, 36, 14, 10, "z"), "red")

    out = []
    cam = 215.0 if cam_in else 0.0
    for p in P:
        if p.grp == "bel":
            out.append(p)
            continue
        out.append(p.moved(dz=dz, dx=dx, cam=cam))
    if R["jacket_chamfer"] > 0:
        for p in out:
            if p.name == "수랭 재킷":
                p.chamfer = R["jacket_chamfer"]
    return out


# ------------------------------------------------------------------ 래스터용 변환
def items(parts, cutaway=False, bellows_rings=True):
    it, an = [], {}
    for p in parts:
        if cutaway and p.cut:
            continue
        col = C[p.col] if isinstance(p.col, str) else p.col
        k = p.p
        if p.kind == "box":
            cx, cy, z, w, d, h = k
            ch = getattr(p, "chamfer", 0)
            if ch:
                g = _chamfer_box(cx, cy, z, w, d, h, ch)
            else:
                g = cbox(cx, cy, z, w, d, h)
            a = (cx + w / 2, cy - d / 2, z + h / 2)
        elif p.kind == "cyl":
            cx, cy, cz, r, h, axis = k
            g = cyl(cx, cy, cz, r, h, axis=axis, n=40 if r > 15 else 20)
            a = (cx + r * 0.7, cy - r * 0.7, cz + h / 2) if axis == "z" else (cx, cy - r, cz)
        else:   # tube → 주름 링
            cx, cy, cz, ro, h, axis, ri = k
            g = []
            if bellows_rings:
                n = max(3, int(h // 7))
                for i in range(n):
                    g += cyl(cx, cy, cz + i * h / n + 1.5, ro, h / n - 3, n=40)
                    g += cyl(cx, cy, cz + i * h / n, ri + 3, h / n, n=40)
            a = (cx + ro * 0.7, cy - ro * 0.7, cz + h / 2)
        it.append((g, col, p.no))
        if p.no not in an:
            an[p.no] = np.array(a, float)
    return it, an


def _chamfer_box(cx, cy, z, w, d, h, c):
    """수직 모서리 4개를 C 면취한 사각기둥"""
    x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2
    ring = [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]
    lo = np.array([[x, y, z] for x, y in ring]); hi = lo + [0, 0, h]
    faces = [lo[::-1].copy(), hi.copy()]
    for i in range(8):
        j = (i + 1) % 8
        faces.append(np.array([lo[i], lo[j], hi[j], hi[i]]))
    return faces


# ------------------------------------------------------------------ CadQuery
def solid(p):
    import cadquery as cq
    k = p.p
    if p.kind == "box":
        cx, cy, z, w, d, h = k
        s = cq.Workplane("XY").box(w, d, h, centered=(True, True, False)).translate((cx, cy, z))
        ch = getattr(p, "chamfer", 0)
        if ch:
            s = s.edges("|Z").chamfer(ch)
        return s.val()
    if p.kind == "cyl":
        cx, cy, cz, r, h, axis = k
        dirv = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[axis]
        base = cq.Vector(cx, cy, cz)
        if h < 0:
            base = base + cq.Vector(*dirv) * h
        return cq.Solid.makeCylinder(r, abs(h), base, cq.Vector(*dirv))
    cx, cy, cz, ro, h, axis, ri = k
    o = cq.Solid.makeCylinder(ro, h, cq.Vector(cx, cy, cz), cq.Vector(0, 0, 1))
    i = cq.Solid.makeCylinder(ri, h, cq.Vector(cx, cy, cz), cq.Vector(0, 0, 1))
    return o.cut(i)


def head_stack_table():
    rows, z = [], WAFER_TOP + STROKE + DIE_T
    for nm, kind, s, h, col in STACK:
        rows.append((nm, h, z, z + h)); z += h
    return rows
