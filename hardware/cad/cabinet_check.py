import os
"""제어반 CP-1 간섭 검사 · STEP 출력.

1) 함체 안: 서로 다른 품번 부품끼리 겹친 부피 (≥ 1 mm³ = 간섭). 같은 품번 안의 겹침은 따로 적는다.
2) 문 개방 0 · 5 · 10 · 15 · 30 · 60 · 90 · 105°: 문 쪽 부품 ↔ 함체 · 장비.
3) 장비(Rev.B 최종, 대기 · 접합 · XY ±10) ↔ 제어반: 겹친 부피와 최소 거리.
결과: checks/cabinet_check.json, step/CP-1_제어반.step, step/장비_제어반_배치.step
"""
import itertools, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import revb, cabinet as cb                           # noqa: E402
from OCP.BRepExtrema import BRepExtrema_DistShapeShape  # noqa: E402
import cadquery as cq                                # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checks")
STP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "step")


def bb_rot(p, deg):
    lo, hi = p.bbox()
    if not deg or p.grp != "door":
        return lo, hi
    c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    r = cb._rot(c, deg)
    return r.min(0), r.max(0)


def overlaps(A, B, sa, sb, ba, bb, same=False, tol=1.0):
    hits, n = [], 0
    pairs = itertools.combinations(range(len(A)), 2) if same else itertools.product(range(len(A)), range(len(B)))
    for i, j in pairs:
        lo = np.maximum(ba[i][0], bb[j][0]); hi = np.minimum(ba[i][1], bb[j][1])
        if np.any(hi - lo <= 1e-6):
            continue
        n += 1
        v = sa[i].intersect(sb[j]).Volume()
        if v > tol:
            hits.append((A[i].no, A[i].name, B[j].no, B[j].name, round(v, 1)))
    return hits, n


def dist(a, b):
    d = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped); d.Perform()
    return round(d.Value(), 1)


def run():
    t0 = time.time()
    P = cb.model()
    S = [cb.solid(p) for p in P]
    Bx = [p.bbox() for p in P]
    res = {"parts": len(P), "bom_items": len(cb.BOM_C)}
    # 1) 함체 안 (문 닫힘)
    hits, n = overlaps(P, P, S, S, Bx, Bx, same=True)
    res["internal"] = dict(checked=n, cross=[h for h in hits if h[0] != h[2]], intra=[h for h in hits if h[0] == h[2]])
    # 2) 문 개방
    st = cb.STATIC(P); ss = [cb.solid(p) for p in st]; sbb = [p.bbox() for p in st]
    M0 = revb.model("final")
    ms = [revb.solid(p) for p in M0]; mbb = [p.bbox() for p in M0]
    door = cb.DOOR(P)
    res["door"] = []
    for deg in (0, 5, 10, 15, 30, 60, 90, 105):
        ds = [cb.solid(p, deg) for p in door]; dbb = [bb_rot(p, deg) for p in door]
        h1, n1 = overlaps(door, st, ds, ss, dbb, sbb)
        h2, n2 = overlaps(door, M0, ds, ms, dbb, mbb)
        dm = dist(cq.Compound.makeCompound(ds), cq.Compound.makeCompound(ms))
        res["door"].append(dict(deg=deg, hits_cabinet=h1, hits_machine=h2, checked=n1 + n2, min_gap_machine=dm))
    # 문 안쪽 부품(주 스위치 본체 · 램프 본체 · 도면 포켓)이 앞 테두리를 지나는 궤적: 0~20° 1° 간격 최소 틈
    inner = [p for p in door if p.name == "도면 포켓" or p.name.endswith("본체")]
    fr = [cb.solid(p) for p in st if p.name == "앞 테두리"]
    fc = cq.Compound.makeCompound(fr)
    sweep = [(d, dist(cq.Compound.makeCompound([cb.solid(p, d) for p in inner]), fc)) for d in range(0, 21)]
    res["door_inner_sweep_min"] = min(sweep, key=lambda t: t[1])
    others = [s for p, s in zip(st, ss) if p.name not in ("왼쪽 측벽", "오른쪽 측벽", "앞 테두리", "천장", "바닥판")]
    res["door_closed_inner_gap"] = dist(cq.Compound.makeCompound([cb.solid(p) for p in inner]), cq.Compound.makeCompound(others))
    # 3) 장비 ↔ 제어반 (장비 자세별)
    cab_c = cq.Compound.makeCompound(S)
    res["machine"] = []
    for label, kw in [("대기", dict(dz=0)), ("접합 (Z −65)", dict(dz=65)), ("접합 · XY +10", dict(dz=65, dx=10)),
                      ("접합 · XY −10", dict(dz=65, dx=-10)), ("카메라 삽입", dict(dz=0, cam_in=True))]:
        M = revb.model("final", **kw)
        mS = [revb.solid(p) for p in M]; mB = [p.bbox() for p in M]
        h, n = overlaps(P, M, S, mS, Bx, mB)
        res["machine"].append(dict(state=label, hits=h, checked=n, min_gap=dist(cab_c, cq.Compound.makeCompound(mS))))
    # 정반 측면 ↔ 함체 측벽 틈 (설계값)
    gr = [s for p, s in zip(M0, ms) if p.name == "베이스 정반"][0]
    wall = [s for p, s in zip(P, S) if p.name == "오른쪽 측벽"][0]
    res["gap_granite_wall"] = dist(gr, wall)
    lo, hi = cb.bbox_all(P)
    res["cabinet_bbox"] = [lo.tolist(), hi.tolist()]
    allp = P + M0
    lo2, hi2 = cb.bbox_all(allp)
    res["layout_bbox"] = [lo2.tolist(), hi2.tolist()]
    res["sec"] = round(time.time() - t0, 1)
    return res, P, S, M0, ms


def export(P, S, M0, ms):
    def asm(parts, sols, name, start=0):
        A = cq.Assembly(name=name)
        for i, (p, s) in enumerate(zip(parts, sols)):
            col = revb.C[p.col] if isinstance(p.col, str) else p.col
            A.add(s, name=f"{start + i:03d}_P{p.no}_{p.name}", color=cq.Color(*col, 1.0))
        return A
    cab = asm(P, S, "CP-1_control_panel")
    os.makedirs(STP, exist_ok=True); cab.save(os.path.join(STP, "CP-1_제어반.step"))
    full = cq.Assembly(name="bonder_with_CP-1")
    full.add(asm(M0, ms, "bonder_RevB"), name="bonder_RevB")
    full.add(asm(P, S, "CP-1_control_panel"), name="CP-1_control_panel")
    full.save(os.path.join(STP, "장비_제어반_배치.step"))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    res, P, S, M0, ms = run()
    json.dump(res, open(os.path.join(OUT, "cabinet_check.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1)[:4000])
    export(P, S, M0, ms)
    print("exported")
