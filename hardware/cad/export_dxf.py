"""STEP 3D 모델 → 2D CAD 도면(DXF) 내보내기.

발표 자료에 그림(PNG)으로만 들어 있던 도면을 CAD에서 열어 편집할 수 있도록, 같은 3D 모델에서
은선 처리(HLR)한 3면도(3각법) · 등각도 · 단면을 DXF로 만든다. 단위 mm, 척도 1:1 (모델 좌표 그대로).

레이어: OUTLINE(외형선) · HIDDEN(숨은선, 파선) · SECTION(단면 윤곽) · CENTER · TEXT · FRAME
치수선은 넣지 않는다 (치수 · 주기는 PNG 도면 참고). 모든 선은 모델 치수와 1:1이라 CAD에서 바로 잴 수 있다.

python export_dxf.py <출력폴더>
"""
import math
import os
import sys
import time

import ezdxf
from ezdxf.enums import TextEntityAlignment
import cadquery as cq
from OCP.BRep import BRep_Builder
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from OCP.GCPnts import GCPnts_TangentialDeflection
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Compound
from OCP.gp import gp_Ax2, gp_Ax3, gp_Dir, gp_Pln, gp_Pnt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

VIEWS = {  # 3각법 (KS B 0001): 정면도 위에 평면도, 오른쪽에 우측면도
    "정면도": ((0, -1, 0), (1, 0, 0)),
    "평면도": ((0, 0, 1), (1, 0, 0)),
    "우측면도": ((1, 0, 0), (0, 1, 0)),
    "등각도": ((1, -1, 1), (1, 1, 0)),
}


def bbox(shape):
    b = Bnd_Box()
    BRepBndLib.Add_s(shape, b)
    return b.Get()


def edges_to_polylines(comp, defl=0.05):
    out = []
    if comp is None or comp.IsNull():
        return out
    ex = TopExp_Explorer(comp, TopAbs_EDGE)
    while ex.More():
        e = TopoDS.Edge_s(ex.Current())
        try:
            c = BRepAdaptor_Curve(e)
            d = GCPnts_TangentialDeflection(c, 0.2, defl)
            pts = [(d.Value(i).X(), d.Value(i).Y()) for i in range(1, d.NbPoints() + 1)]
            if len(pts) >= 2:
                out.append(pts)
        except Exception:
            pass
        ex.Next()
    return out


def hlr(shape, view):
    vd, xd = VIEWS[view]
    ax = gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*vd), gp_Dir(*xd))
    algo = HLRBRep_Algo()
    algo.Add(shape)
    algo.Projector(HLRAlgo_Projector(ax))
    algo.Update()
    algo.Hide()
    h = HLRBRep_HLRToShape(algo)
    vis = edges_to_polylines(h.VCompound()) + edges_to_polylines(h.OutLineVCompound()) + edges_to_polylines(h.Rg1LineVCompound())
    hid = edges_to_polylines(h.HCompound()) + edges_to_polylines(h.OutLineHCompound())
    return vis, hid


def section(shape, origin, normal, xdir):
    """단면: 평면으로 자른 윤곽선을 평면 좌표(u, v)로"""
    pln = gp_Pln(gp_Ax3(gp_Pnt(*origin), gp_Dir(*normal), gp_Dir(*xdir)))
    sec = BRepAlgoAPI_Section(shape, pln, False)
    sec.ComputePCurveOn1(True)
    sec.Approximation(True)
    sec.Build()
    polys = []
    ex = TopExp_Explorer(sec.Shape(), TopAbs_EDGE)
    xd = gp_Dir(*xdir)
    nd = gp_Dir(*normal)
    yd = nd.Crossed(xd)
    ox, oy, oz = origin
    while ex.More():
        e = TopoDS.Edge_s(ex.Current())
        c = BRepAdaptor_Curve(e)
        d = GCPnts_TangentialDeflection(c, 0.2, 0.05)
        pts = []
        for i in range(1, d.NbPoints() + 1):
            p = d.Value(i)
            dx, dy, dz = p.X() - ox, p.Y() - oy, p.Z() - oz
            pts.append((dx * xd.X() + dy * xd.Y() + dz * xd.Z(), dx * yd.X() + dy * yd.Y() + dz * yd.Z()))
        if len(pts) >= 2:
            polys.append(pts)
        ex.Next()
    return polys


def extent(polys):
    xs = [p[0] for pl in polys for p in pl]
    ys = [p[1] for pl in polys for p in pl]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else (0, 0, 1, 1)


def new_doc():
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    doc.header["$INSUNITS"] = 4
    doc.styles.new("KR", dxfattribs={"font": "malgun.ttf"})
    L = doc.layers
    L.add("OUTLINE", color=7, lineweight=50)
    L.add("HIDDEN", color=8, linetype="DASHED", lineweight=25)
    L.add("SECTION", color=1, lineweight=50)
    L.add("CENTER", color=3, linetype="CENTER", lineweight=18)
    L.add("TEXT", color=7)
    L.add("FRAME", color=7, lineweight=35)
    doc.header["$LTSCALE"] = 5
    return doc


def put(msp, polys, dx, dy, layer):
    for pl in polys:
        msp.add_lwpolyline([(x + dx, y + dy) for x, y in pl], dxfattribs={"layer": layer})


def text(msp, s, x, y, h, align=TextEntityAlignment.LEFT):
    msp.add_text(s, height=h, dxfattribs={"layer": "TEXT", "style": "KR"}).set_placement((x, y), align=align)


def sheet(path, title, views, note="", gap=None):
    """views: [(이름, 외형선, 숨은선, 단면, (col,row))] — col/row 는 3각법 배치 격자"""
    doc = new_doc()
    msp = doc.modelspace()
    ext = {}
    for name, vis, hid, sec, cr in views:
        ext[name] = extent(vis + hid + sec)
    W = max(e[2] - e[0] for e in ext.values())
    H = max(e[3] - e[1] for e in ext.values())
    g = gap if gap is not None else 0.25 * max(W, H)
    cw, rh = W + g, H + g
    for name, vis, hid, sec, (c, r) in views:
        x0, y0, x1, y1 = ext[name]
        # 격자 칸 중심에 맞춤 (정면도 · 평면도 · 우측면도는 축이 맞도록 중심 정렬)
        cx, cy = c * cw, r * rh
        dx, dy = cx - (x0 + x1) / 2, cy - (y0 + y1) / 2
        put(msp, hid, dx, dy, "HIDDEN")
        put(msp, vis, dx, dy, "OUTLINE")
        put(msp, sec, dx, dy, "SECTION")
        text(msp, name, cx, cy - (y1 - y0) / 2 - 0.08 * g - 0.04 * H, 0.035 * max(W, H), TextEntityAlignment.TOP_CENTER)
    allx = [c * cw for *_, (c, r) in views]
    ally = [r * rh for *_, (c, r) in views]
    fx0, fx1 = min(allx) - cw / 2, max(allx) + cw / 2
    fy0, fy1 = min(ally) - rh / 2 - 0.25 * H, max(ally) + rh / 2
    msp.add_lwpolyline([(fx0, fy0), (fx1, fy0), (fx1, fy1), (fx0, fy1)], close=True, dxfattribs={"layer": "FRAME"})
    th = 0.03 * max(W, H)
    tb_w, tb_h = 0.55 * (fx1 - fx0), 4.2 * th
    tx, ty = fx1 - tb_w, fy0
    msp.add_lwpolyline([(tx, ty), (fx1, ty), (fx1, ty + tb_h), (tx, ty + tb_h)], close=True, dxfattribs={"layer": "FRAME"})
    text(msp, title, tx + th * 0.5, ty + tb_h - 1.4 * th, th * 1.1)
    text(msp, "교육용 Cu–Cu 하이브리드 TC 본더 · 21조 · 단위 mm · 척도 1:1 (모델 좌표) · 3각법", tx + th * 0.5, ty + tb_h - 2.7 * th, th * 0.6)
    if note:
        text(msp, note, tx + th * 0.5, ty + tb_h - 3.7 * th, th * 0.55)
    doc.saveas(path)


def load_step(p):
    return cq.importers.importStep(p).val().wrapped


def three_views(shape, iso=True):
    out = []
    for nm, cr in (("정면도", (0, 0)), ("평면도", (0, 1)), ("우측면도", (1, 0))):
        v, h = hlr(shape, nm)
        out.append((nm, v, h, [], cr))
    if iso:
        v, h = hlr(shape, "등각도")
        out.append(("등각도 (참고)", v, [], [], (1, 1)))
    return out


def compound(shapes):
    comp = TopoDS_Compound()
    b = BRep_Builder()
    b.MakeCompound(comp)
    for s in shapes:
        b.Add(comp, s)
    return comp


def main(out):
    import revb
    os.makedirs(out, exist_ok=True)
    STEP = os.path.join(HERE, "step")
    RIG = os.path.join(HERE, "..", "mini_rig", "mini_rig.step")
    jobs = []
    t0 = time.time()

    # 1. 중간 제출 장비 (CAD_01 · 02) — 재작성 STEP
    mid = load_step(os.path.join(STEP, "TC_Bonder_Rev-B_rebuilt.step"))
    sheet(os.path.join(out, "CAD_01-02_중간_조립_3면도.dxf"), "CAD_01·02 중간 제출 장비 3면도 (부품 19개)", three_views(mid),
          "출처: hardware/cad/step/TC_Bonder_Rev-B_rebuilt.step (중간 제출 STEP과 19/19 일치)")
    jobs.append("CAD_01-02")
    # CAD_03 단면 A-A: 중간 장비를 Y 중심 평면으로 자름
    x0, y0, z0, x1, y1, z1 = bbox(mid)
    sec = section(mid, (0, (y0 + y1) / 2, 0), (0, -1, 0), (1, 0, 0))
    v, h = hlr(mid, "정면도")
    sheet(os.path.join(out, "CAD_03_중간_단면_A-A.dxf"), "CAD_03 단면도 A-A (Y 중심 평면)",
          [("단면 A-A", [], [], sec, (0, 0)), ("정면도 (참고)", v, [], [], (1, 0))])
    jobs.append("CAD_03")

    # 2. Rev.B 최종안 (CAD_08 · 09)
    parts = revb.model("final")
    solids = [revb.solid(p).wrapped for p in parts]
    revB = compound(solids)
    sheet(os.path.join(out, "CAD_08-09_RevB_조립_3면도.dxf"), "CAD_08·09 Rev.B 최종 치수 조립 3면도 (부품 78개)", three_views(revB),
          "출처: hardware/cad/revb.py model('final') = step/RevB_final_remodel.step")
    jobs.append("CAD_08-09")
    # CAD_10 헤드 적층 단면: 헤드 부품(13~19 · 다이)을 헤드 축 중심 평면으로 자름
    head = [s for p, s in zip(parts, solids) if p.no in (0, 13, 14, 15, 16, 17, 18, 19)]
    hc = compound(head)
    hx0, hy0, hz0, hx1, hy1, hz1 = bbox(hc)
    sec = section(hc, ((hx0 + hx1) / 2, (hy0 + hy1) / 2, 0), (0, -1, 0), (1, 0, 0))
    v, h = hlr(hc, "정면도")
    sheet(os.path.join(out, "CAD_10_RevB_헤드적층_단면.dxf"), "CAD_10 헤드 적층 단면 (다이 · 툴 · AlN · MACOR · 재킷 · 짐벌 · 로드셀 · 축 · 벨로즈)",
          [("헤드 단면 (중심 평면)", [], [], sec, (0, 0)), ("헤드 정면도", v, h, [], (1, 0))])
    jobs.append("CAD_10")
    # CAD_04 · 05 부품도: 헤드 핵심 부품을 부품별 3면도로
    for no, nm in ((18, "AlN_펄스히터"), (19, "WC_본딩툴"), (17, "MACOR_단열홀더"), (16, "수랭재킷")):
        sh = [s for p, s in zip(parts, solids) if p.no == no][0]
        sheet(os.path.join(out, f"CAD_04-05_부품도_{nm}.dxf"), f"부품도 · {nm.replace('_', ' ')} (Rev.B 부품 {no})", three_views(sh),
              "중간 CAD_04 · 05 부품도에 해당 (치수는 Rev.B 최종값)", gap=None)
    jobs.append("CAD_04-05")

    # 3. 제어반 (CAD_11) · 장비 + 제어반 배치
    cab = load_step(os.path.join(STEP, "CP-1_제어반.step"))
    sheet(os.path.join(out, "CAD_11_제어반_CP-1_3면도.dxf"), "CAD_11 제어반 CP-1 3면도 (360 × 262 × 780)", three_views(cab),
          "출처: hardware/cad/step/CP-1_제어반.step · 부품표는 hardware/bom/control_cabinet_CP-1_bom.csv")
    lay = load_step(os.path.join(STEP, "장비_제어반_배치.step"))
    v1, h1 = hlr(lay, "평면도")
    v2, h2 = hlr(lay, "정면도")
    sheet(os.path.join(out, "CAD_11_장비_제어반_배치도.dxf"), "장비 + 제어반 배치 (평면 · 정면)",
          [("정면도", v2, [], [], (0, 0)), ("평면도", v1, [], [], (0, 1))])
    jobs.append("CAD_11")

    # 4. 미니 리그 (RIG_01 · 02)
    rig = load_step(RIG)
    sheet(os.path.join(out, "RIG_01-02_미니리그_3면도.dxf"), "RIG_01·02 미니 리그 3면도 (부품 40개)", three_views(rig),
          "출처: hardware/mini_rig/mini_rig.step · 부품표는 hardware/bom/mini_rig_bom.csv")
    jobs.append("RIG_01-02")
    print(f"{len(jobs)} 도면 · {time.time() - t0:.0f} s → {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "dxf"))
