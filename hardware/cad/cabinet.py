"""제어반 CP-1 3D 모델 (장비 왼쪽에 따로 서는 전장 캐비닛).

치수는 영상 ⑤ Blender 제어반(video4/cabinet.py · build_cabinet)과 같다.
구성은 control/figs_safety.py 의 WIR_01 전장 블록도와 같다. 영상 화각 밖이라 Blender 모델에 없던
척 히터 SSR · 실시간 제어기는 오른쪽 측벽 보조판에, 주 스위치 본체는 문 안쪽에 둔다.

- 함체 360 W × 240 D × 740 H (+ 문 22, 받침 40) → 설치 치수 360 × 262 × 780 (손잡이 포함 깊이 286)
- 장비 정반(590 × 540) 왼쪽 면에서 115 mm 떨어져 선다. 본체 KPI 풋프린트(≤ 600)는 그대로.
- 문 경첩은 왼쪽 앞 모서리, 바깥으로 연다.

좌표·단위는 revb.py 와 같다: 정반 윗면 z = 0, 장비 중심 x = 0, 앞쪽이 −y, 바닥 z = −100, mm.
"""
import math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import revb                                           # noqa: E402
from revb import Part                                 # noqa: E402

X0, X1, Y0, Y1, Z0, Z1 = -770.0, -410.0, -160.0, 80.0, -60.0, 680.0
PY = Y1 - 8.0              # 마운팅 판 앞면
FY = Y0 - 22.0             # 문 앞면
HINGE = (X0 - 2.0, Y0 - 11.0)
FLOOR = -100.0

COL = dict(cab=(0.66, 0.68, 0.67), zinc=(0.70, 0.71, 0.72), duct=(0.52, 0.53, 0.54), white=(0.86, 0.86, 0.84),
           grey=(0.33, 0.34, 0.36), blue=(0.10, 0.28, 0.66), gy=(0.55, 0.70, 0.10), yellow=(0.93, 0.78, 0.10),
           red=(0.78, 0.16, 0.14), black=(0.09, 0.09, 0.10), vent=(0.74, 0.75, 0.76), al=(0.78, 0.79, 0.81),
           al_dk=(0.40, 0.41, 0.44), steel=(0.52, 0.54, 0.57), rubber=(0.07, 0.07, 0.08), label=(0.95, 0.95, 0.93),
           lamp_w=(0.90, 0.90, 0.86), lamp_r=(0.80, 0.12, 0.10), lamp_g=(0.15, 0.62, 0.28), lamp_b=(0.12, 0.35, 0.80),
           chrome=(0.80, 0.81, 0.83), cable=(0.12, 0.12, 0.13), cable_o=(0.85, 0.45, 0.10))

BOM_C = [
    (25, "제어반 함체 · 문", "강판 t1.5 RAL 7035 · 360×240×740 · 받침 40", 1),
    (26, "주 스위치", "문 장착 회전형 2P 25 A · OFF 에서만 문 열림", 1),
    (27, "퓨즈 홀더", "2P 10×38 · gG 16 A", 1),
    (28, "누전차단기", "2P 20 A · 30 mA", 1),
    (29, "분기 차단기 (MCB)", "1P C16 · C10 · C6 (히터 버스 · 서보 · 24 V)", 3),
    (30, "노이즈 필터", "단상 250 V 20 A", 1),
    (31, "안전 릴레이 (설정형)", "PL d · Cat.3 · 그룹 SR1 · SR2 · 가스 출력 Q3", 1),
    (32, "TC2 한계 제어기", "K 열전대 · 430 °C 래치 · 45 mm", 1),
    (33, "접촉기 K1 · K2", "AC-1 20 A · 미러 접점 (용착 감시)", 2),
    (34, "MOSFET 히터 드라이버", "48 V 30 A · PWM 10 ms · 방열판", 1),
    (35, "48 V DC 전원", "1.2 kW · AlN 펄스 히터용", 1),
    (36, "SMPS 24 V", "10 A · 제어 · 센서 · 안전 회로", 1),
    (37, "서보 드라이브", "200 W · EtherCAT · STO 2채널 · SBC", 1),
    (38, "SSR (척 시스 히터)", "단상 25 A 제로크로스 · 방열판", 1),
    (39, "실시간 제어기", "1 kHz · EtherCAT 마스터 · 측벽 장착", 1),
    (40, "판 · 레일 · 덕트 · 단자대", "아연판 · DIN 35 × 4 · 덕트 40×60 · 단자 38 P", 1),
    (41, "문 램프 · RESET", "Ø22 POWER · FAULT · READY · RESET (청색)", 4),
    (42, "장비 연결 케이블", "전원 · 신호 2 조 · 바닥 → 정반 하부", 2),
]
NAMES = {n: a for n, a, *_ in BOM_C}


def B(no, x0, x1, y0, y1, z0, z1, col, grp="cab", name=None):
    """두 모서리 좌표로 상자 부품"""
    return Part(no, name or NAMES[no], "box", ((x0 + x1) / 2, (y0 + y1) / 2, z0, x1 - x0, y1 - y0, z1 - z0),
                COL[col] if isinstance(col, str) else col, grp)


def Cy(no, cx, cy, cz, r, h, axis, col, grp="cab", name=None):
    return Part(no, name or NAMES[no], "cyl", (cx, cy, cz, r, h, axis), COL[col] if isinstance(col, str) else col, grp)


def model():
    P = []
    a = P.append
    # 25 함체: 받침 · 뒤판 · 측벽 · 천장 · 바닥 · 앞 테두리
    a(B(25, X0 + 10, X1 - 10, Y0 + 10, Y1 - 10, FLOOR, Z0, "rubber", name="받침"))
    a(B(25, X0, X1, Y1 - 3, Y1, Z0, Z1, "cab", name="뒤판"))
    a(B(25, X0, X0 + 3, Y0, Y1 - 3, Z0, Z1, "cab", name="왼쪽 측벽"))
    a(B(25, X1 - 3, X1, Y0, Y1 - 3, Z0, Z1, "cab", name="오른쪽 측벽"))
    a(B(25, X0 + 3, X1 - 3, Y0, Y1 - 3, Z1 - 3, Z1, "cab", name="천장"))
    a(B(25, X0 + 3, X1 - 3, Y0, Y1 - 3, Z0, Z0 + 3, "cab", name="바닥판"))
    a(B(25, X0 + 3, X0 + 20, Y0, Y0 + 22, Z0 + 3, Z1 - 3, "cab", name="앞 테두리"))
    a(B(25, X1 - 20, X1 - 3, Y0, Y0 + 22, Z0 + 3, Z1 - 3, "cab", name="앞 테두리"))
    a(B(25, X0 + 20, X1 - 20, Y0, Y0 + 22, Z1 - 20, Z1 - 3, "cab", name="앞 테두리"))
    a(B(25, X0 + 20, X1 - 20, Y0, Y0 + 22, Z0 + 3, Z0 + 20, "cab", name="앞 테두리"))
    # 40 마운팅 판 · 덕트 · DIN 레일 · 단자대
    a(B(40, X0 + 20, X1 - 20, Y1 - 8, Y1 - 3, Z0 + 20, Z1 - 20, "zinc", name="마운팅 판"))
    for z0 in (600, 420, 240, 62):
        a(B(40, -708, -472, PY - 60, PY, z0, z0 + 40, "duct", name="배선 덕트"))
    for x0 in (-750, -470):
        a(B(40, x0, x0 + 40, PY - 60, PY, -40, 640, "duct", name="배선 덕트"))
    for zc in (537, 357, 177, 20):
        a(B(40, -706, -474, PY - 7.5, PY, zc - 17.5, zc + 17.5, "steel", name="DIN 레일"))
    for k in range(38):
        x = -704 + k * 5.4
        c = "grey" if k % 9 not in (6, 7) else ("blue" if k % 9 == 6 else "gy")
        a(B(40, x, x + 5.0, PY - 46, PY - 7.5, -8, 50, c, name="단자대"))
    # 1열 (z 492~582): 27 퓨즈 홀더 · 28 누전차단기 · 29 MCB × 3 · 30 노이즈 필터
    def breaker(no, x, w):
        a(B(no, x, x + w, PY - 64, PY - 7.5, 492, 582, "white"))
        a(B(no, x + 2, x + w - 2, PY - 70, PY - 64, 515, 560, "white"))
        a(B(no, x + w / 2 - 4, x + w / 2 + 4, PY - 80, PY - 70, 532, 548, "black"))
    breaker(27, -702, 36); breaker(28, -662, 36)
    a(Cy(28, -644, PY - 70, 572, 3.2, -4, "y", "yellow"))
    for x in (-620, -600, -580):
        breaker(29, x, 18)
    a(B(30, -556, -480, PY - 52, PY - 7.5, 498, 576, "al"))
    # 2열 (z 302~412): 31 안전 릴레이 · 32 TC2 · 33 K1 · K2 · 34 MOSFET
    a(B(31, -702, -679.5, PY - 66, PY - 7.5, 302, 412, "grey"))
    a(B(31, -701.5, -680, PY - 66.4, PY - 66, 318, 396, "yellow"))
    a(B(32, -670, -625, PY - 64, PY - 7.5, 302, 412, "black"))
    a(B(32, -666, -629, PY - 64.4, PY - 64, 368, 392, (0.02, 0.02, 0.02)))
    for no, x, w in ((31, -702, 22.5), (32, -670, 45), (33, -615, 45), (33, -565, 45)):
        for z in (412, 296):
            a(B(no, x + 1, x + w - 1, PY - 58, PY - 7.5, z, z + 6, "grey", name="단자부"))
    for x in (-615, -565):
        a(B(33, x, x + 45, PY - 60, PY - 7.5, 302, 412, "grey"))
        a(B(33, x + 4, x + 41, PY - 76, PY - 60, 318, 396, "grey"))
        a(B(33, x + 6, x + 39, PY - 88, PY - 76, 340, 372, "white"))
    a(B(34, -512, -474, PY - 20, PY - 7.5, 304, 410, "al_dk"))
    for k in range(8):
        a(B(34, -511 + k * 4.8, -509 + k * 4.8, PY - 58, PY - 20, 306, 408, "al_dk", name="방열 핀"))
    # 3열 (z 112~238): 35 48 V 전원 · 36 SMPS · 37 서보 드라이브
    a(B(35, -706, -586, PY - 66, PY - 7.5, 118, 238, "vent"))
    a(B(36, -580, -540, PY - 62, PY - 7.5, 125, 235, "vent"))
    a(B(37, -532, -478, PY - 78, PY - 7.5, 112, 238, "black"))
    for z in (180, 160, 140):
        a(B(37, -524, -486, PY - 84, PY - 78, z - 6, z + 6, "grey", name="커넥터"))
    # 오른쪽 측벽 보조판: 38 SSR · 39 실시간 제어기
    a(B(40, X1 - 6, X1 - 3, Y0 + 30, Y1 - 40, 120, 460, "zinc", name="측벽 보조판"))
    a(B(38, -446, X1 - 6, -110, -50, 140, 240, "al_dk", name="SSR 방열판"))
    a(B(38, -476, -446, -102.5, -57.5, 161, 219, "black", name="SSR"))
    a(B(39, -451, X1 - 6, -115, -15, 300, 440, "grey"))
    a(B(39, -455, -451, -105, -25, 330, 420, "black", name="커넥터"))
    # 42 장비 연결 케이블 (함체 바닥 → 바닥 → 정반 하부)
    for y, r, c in ((40, 4.0, "cable"), (20, 3.0, "cable_o")):
        a(Cy(42, -415, y, FLOOR + r, r, Z0 - (FLOOR + r), "z", c))
        a(Cy(42, -415, y, FLOOR + r, r, 115, "x", c))
    # ---------------- 문 (grp="door"): 경첩 X0, Y0 기준으로 회전
    a(B(25, X0 + 1, X1 - 1, FY, Y0, Z0 + 2, Z1 - 2, "cab", "door", name="문"))
    a(B(25, X0 + 60, X0 + 220, Y0 + 0.5, Y0 + 14, 120, 260, "grey", "door", name="도면 포켓"))
    for z in (40, 330, 620):
        a(Cy(25, HINGE[0], HINGE[1], z, 5, 40, "z", "black", "door", name="경첩"))
    a(B(25, -440, -424, FY - 22, FY - 4, 250, 340, "black", "door", name="문 손잡이"))
    a(B(25, -444, -420, FY - 4, FY, 240, 350, "black", "door", name="문 손잡이"))
    a(B(25, -690, -560, FY - 1.2, FY, 600, 630, "label", "door", name="명판 CP-1"))
    a(B(26, -503, -437, FY - 2, FY, 527, 593, "yellow", "door", name="주 스위치 명판"))
    a(Cy(26, -470, FY - 2, 560, 16, -12, "y", "red", "door", name="주 스위치 손잡이"))
    a(B(26, -495, -445, FY - 24, FY - 14, 553, 567, "red", "door", name="주 스위치 손잡이"))
    a(B(26, -495, -445, Y0, Y0 + 48, 528, 592, "grey", "door", name="주 스위치 본체"))
    for x, c, nm in ((-680, "lamp_w", "POWER"), (-630, "lamp_r", "FAULT"), (-580, "lamp_g", "READY"),
                     (-520, "lamp_b", "RESET")):
        r = 17 if nm == "RESET" else 15
        a(Cy(41, x, FY, 440, r, -5, "y", "chrome", "door", name=f"{nm} 링"))
        a(Cy(41, x, FY - 5, 440, r - 4.5, -4.5 if nm != "RESET" else -6.5, "y", c, "door", name=nm))
        a(Cy(41, x, Y0, 440, 14, 42, "y", "grey", "door", name=f"{nm} 본체"))
    return P


DOOR = lambda P: [p for p in P if p.grp == "door"]
STATIC = lambda P: [p for p in P if p.grp != "door"]


# ------------------------------------------------------------------ 래스터용 (문 회전 포함)
def _rot(pts, deg):
    """문 개방 각도(°): 경첩 축(z) 둘레로 회전, +각 = 바깥(−y)으로 열림"""
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    q = np.array(pts, float).copy()
    x, y = q[..., 0] - HINGE[0], q[..., 1] - HINGE[1]
    q[..., 0] = HINGE[0] + x * c + y * s
    q[..., 1] = HINGE[1] - x * s + y * c
    return q


def items(parts, door_deg=0.0):
    it, an = revb.items(parts, cutaway=False)
    if door_deg:
        it = [([_rot(f, door_deg) for f in g], c, no) if p.grp == "door" else (g, c, no)
              for (g, c, no), p in zip(it, parts)]
    return it, an


def solid(p, door_deg=0.0):
    s = revb.solid(p)
    if door_deg and p.grp == "door":
        import cadquery as cq
        s = s.rotate(cq.Vector(HINGE[0], HINGE[1], 0), cq.Vector(HINGE[0], HINGE[1], 1), -door_deg)
    return s


def bbox_all(parts):
    lo = np.min([p.bbox()[0] for p in parts], 0); hi = np.max([p.bbox()[1] for p in parts], 0)
    return lo, hi


if __name__ == "__main__":
    P = model()
    lo, hi = bbox_all(P)
    print(len(P), "solids", "bbox", lo, hi, "size", hi - lo)
