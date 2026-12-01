"""TC 본더 Rev-B 3D 솔리드 모델 (CadQuery).

TC_Bonder_Rev-B.step 을 만든 원본 코드가 지워져, 남은 STEP 파일을 부품별로 분석해
(바운딩 박스 · 부피 · 면 구성) 같은 형상이 나오도록 다시 작성했다.
좌표: X 폭, Y 깊이, Z 높이 (0 = 베이스 플레이트 아랫면), 원점은 본딩 툴 축. 단위 mm.

부품 치수의 근거는 TC본더_프로젝트_핸드오프.md 6절.
"""
import cadquery as cq

T_ISO = 8.0          # 세라믹 단열재 두께 (설계 변수 4~12 mm)


def box(x0, y0, z0, x1, y1, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def zcyl(r, z0, z1, x=0, y=0):
    return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(r).extrude(z1 - z0)


def bore(r, axis, a0, a1, p, q):
    """축 방향 원통 (axis='x' 이면 (y, z) = (p, q))"""
    if axis == "x":
        return cq.Workplane("YZ").workplane(offset=a0).center(p, q).circle(r).extrude(a1 - a0)
    return cq.Workplane("XZ").workplane(offset=-a1).center(p, q).circle(r).extrude(a1 - a0)


# ------------------------------------------------------------------ 프레임
def base_plate():
    return box(-260, -260, 0, 260, 260, 50)


def gantry_columns():
    return box(-220, -60, 50, -160, 60, 600).union(box(160, -60, 50, 220, 60, 600))


def top_beam():
    return box(-220, -60, 600, 220, 60, 650)


def anvil_pedestal():
    return box(-110, -110, 50, 110, 110, 171)


def z_rail():
    return box(-14, 40, 200, 14, 60, 600)


def z_carriage():
    return box(-45, -30, 380, 45, 50, 450)


def uvw_stage():
    return box(-80, -80, 171, 80, 80, 216)


def optics_module():
    return box(62, -35, 250, 148, 35, 294)


# ------------------------------------------------------------------ 본딩 헤드 (아래 → 위)
def tool():
    """WC 툴: 접합면 12×12 → 16×16 테이퍼(5) + 16×16 생크(7) + Ø22 플랜지(3), 진공 Ø1.0 관통"""
    tip = (cq.Workplane("XY").workplane(offset=254).rect(12, 12)
           .workplane(offset=5).rect(16, 16).loft())
    shank = box(-8, -8, 259, 8, 8, 266)
    flange = zcyl(11, 266, 269)
    return tip.union(shank).union(flange).cut(zcyl(0.5, 254, 269))


def heater_block():
    """Cu 히터 블록 40×40×20: 툴 플랜지 자리 Ø22×3, 카트리지 Ø6.35 ×2 (Y 관통), 진공 Ø4, 열전대 Ø1.5"""
    b = box(-20, -20, 269, 20, 20, 289)
    b = b.cut(zcyl(11, 269, 272)).cut(zcyl(2, 272, 289))
    for x in (-11, 11):
        b = b.cut(bore(3.175, "y", -20, 20, x, 279))
    return b.cut(bore(0.75, "x", 2, 20, 0, 272))


def ceramic_break(t=T_ISO):
    """MACOR 단열재 50×50×t: 릴리프 슬롯 22×5 ×4, 모서리 Ø5.5 ×4, 진공 Ø5"""
    z0, z1 = 289, 289 + t
    b = box(-25, -25, z0, 25, 25, z1).cut(zcyl(2.5, z0, z1))
    for sx in (-18, 18):
        for sy in (-18, 18):
            b = b.cut(zcyl(2.75, z0, z1, sx, sy))
    for s in (-1, 1):
        b = b.cut(box(-11, 16.5 * s if s > 0 else -21.5, z0, 11, 21.5 if s > 0 else -16.5, z1))
        b = b.cut(box(16.5 if s > 0 else -21.5, -11, z0, 21.5 if s > 0 else -16.5, 11, z1))
    return b


def cooling_jacket():
    """Cu 쿨링 자켓 70×70×25: Ø8 교차 보어 4개, 포트 보스 Ø14 ×2 (Y=−20), 진공 Ø6"""
    zc = 309.5
    b = box(-35, -35, 297, 35, 35, 322)
    for s in (-1, 1):
        b = b.union(bore(7, "x", 35 if s > 0 else -47, 47 if s > 0 else -35, -20, zc))
    b = b.cut(zcyl(3, 297, 322))
    b = b.cut(bore(4, "x", -47, 47, -20, zc)).cut(bore(4, "x", -35, 35, 20, zc))
    for x in (-20, 20):
        b = b.cut(bore(4, "y", -35, 35, x, zc))
    return b


def gimbal():
    """짐벌 60×60×18: 윗면 R40 구면 시트, 잠금 M4 ×4 (Ø4.5), 진공 Ø6"""
    b = box(-30, -30, 322, 30, 30, 340)
    b = b.cut(cq.Workplane("XY").sphere(40).translate((0, 0, 376.0)))
    b = b.cut(zcyl(3, 322, 340))
    for sx in (-24, 24):
        for sy in (-24, 24):
            b = b.cut(zcyl(2.25, 322, 340, sx, sy))
    return b


def load_cell():
    """로드셀 Ø40×20 + 위·아래 Ø20 허브 (3 / 2 mm)"""
    return zcyl(10, 340, 342).union(zcyl(20, 342, 362)).union(zcyl(10, 362, 365))


def mount_plate():
    """Z 캐리지 마운트 90×70×15: M6 관통 Ø6.6 ×4, 중앙 Ø22"""
    b = box(-45, -35, 365, 45, 35, 380).cut(zcyl(11, 365, 380))
    for sx in (-32, 32):
        for sy in (-25, 25):
            b = b.cut(zcyl(3.3, 365, 380, sx, sy))
    return b


# ------------------------------------------------------------------ 하부 척
def thermal_chuck():
    """Cu 열 척 100×100×20: 카트리지 Ø6.35 ×2 (X 관통), 진공 Ø4, 윗면 흡착 홈(링 + 십자, 폭 2, 깊이 1.2)"""
    b = box(-50, -50, 226, 50, 50, 246).cut(zcyl(2, 226, 246))
    for y in (-25, 25):
        b = b.cut(bore(3.175, "x", -50, 50, y, 236))
    groove = (zcyl(14, 244.8, 246).cut(zcyl(12, 244.8, 246))
              .union(box(-14, -1, 244.8, 14, 1, 246)).union(box(-1, -14, 244.8, 1, 14, 246)))
    return b.cut(groove)


def chuck_break():
    """척 세라믹 단열판 100×100×10: 슬롯 44×8 ×4, 진공 Ø6"""
    b = box(-50, -50, 216, 50, 50, 226).cut(zcyl(3, 216, 226))
    b = b.cut(box(-22, -40, 216, 22, -32, 226)).cut(box(-22, 32, 216, 22, 40, 226))
    b = b.cut(box(-40, -22, 216, -32, 22, 226)).cut(box(32, -22, 216, 40, 22, 226))
    return b


def substrate():
    return box(-15, -15, 246, 15, 15, 251)


def die():
    return box(-5, -5, 251, 5, 5, 254)


PARTS = [("01-base-plate", base_plate, (0.25, 0.25, 0.28)), ("02-gantry-columns", gantry_columns, (0.70, 0.72, 0.75)),
         ("03-top-beam", top_beam, (0.70, 0.72, 0.75)), ("12-anvil-pedestal", anvil_pedestal, (0.45, 0.47, 0.50)),
         ("P1-z-rail", z_rail, (0.55, 0.57, 0.60)), ("P2-z-carriage", z_carriage, (0.35, 0.37, 0.40)),
         ("P3-uvw-stage", uvw_stage, (0.15, 0.15, 0.17)), ("P4-optics-module", optics_module, (0.10, 0.10, 0.12)),
         ("10-tool", tool, (0.35, 0.36, 0.38)), ("09-heater-block", heater_block, (0.72, 0.42, 0.25)),
         ("08-ceramic-break", ceramic_break, (0.95, 0.93, 0.87)), ("07-cooling-jacket", cooling_jacket, (0.80, 0.50, 0.30)),
         ("06-gimbal", gimbal, (0.40, 0.42, 0.45)), ("05-load-cell", load_cell, (0.60, 0.62, 0.65)),
         ("04-mount-plate", mount_plate, (0.55, 0.57, 0.60)), ("11-thermal-chuck", thermal_chuck, (0.72, 0.42, 0.25)),
         ("13-chuck-break", chuck_break, (0.95, 0.93, 0.87)), ("W1-substrate", substrate, (0.30, 0.50, 0.35)),
         ("W2-die", die, (0.36, 0.42, 0.58))]


def assembly():
    a = cq.Assembly(name="TC_Bonder_Rev-B")
    for name, fn, col in PARTS:
        a.add(fn(), name=name, color=cq.Color(*col))
    return a


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "TC_Bonder_Rev-B_rebuilt.step"
    assembly().save(out)
    print("저장:", out)
