import os
"""Rev.B 재모델링 간섭 해석.

1) 정적 간섭: 모든 부품 쌍의 겹친 부피 (CadQuery 불리언). 경계 상자로 먼저 거르고,
   경계 상자가 겹치는 쌍만 솔리드 교집합을 계산한다. 1 mm³ 이상이면 간섭.
2) 동작 간섭: Z 0~65 mm, 카메라 격납/삽입, XY ±10 mm 에서 같은 검사를 반복하고,
   핵심 부품 쌍의 최소 거리를 기록한다.
결과는 checks/interference.json 으로 저장한다.
"""
import json, itertools, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import revb
from OCP.BRepExtrema import BRepExtrema_DistShapeShape

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checks")


def volumes(parts, tol=1.0):
    sols = [revb.solid(p) for p in parts]
    bb = [p.bbox() for p in parts]
    hits, checked = [], 0
    for i, j in itertools.combinations(range(len(parts)), 2):
        lo = np.maximum(bb[i][0], bb[j][0]); hi = np.minimum(bb[i][1], bb[j][1])
        if np.any(hi - lo <= 1e-6):
            continue
        checked += 1
        v = sols[i].intersect(sols[j]).Volume()
        if v > tol:
            hits.append((parts[i].name, parts[j].name, round(v, 1)))
    return hits, checked, sols


def dist(a, b):
    d = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped)
    d.Perform()
    return d.Value()


def group(parts, names):
    return [p for p in parts if p.name in names]


STATES = [("대기 · 카메라 격납", dict(dz=0, cam_in=False)),
          ("대기 · 카메라 삽입 (정렬)", dict(dz=0, cam_in=True)),
          ("하강 65 mm (접합)", dict(dz=65, cam_in=False)),
          ("하강 65 · XY +10 mm", dict(dz=65, dx=10)),
          ("하강 65 · XY −10 mm", dict(dz=65, dx=-10))]


def run():
    res = {}
    for rev in ("v0", "final"):
        res[rev] = {}
        for label, kw in STATES:
            t = time.time()
            parts = revb.model(rev, **kw)
            hits, checked, _ = volumes(parts)
            bl = [q.length for q in parts if q.name == "용접 벨로즈"][0]
            if bl < 20:
                hits.append(("용접 벨로즈", f"최소 압축장 20 mm 미만 (필요 길이 {bl:.0f} mm)", 0))
            res[rev][label] = dict(hits=hits, pairs=len(parts) * (len(parts) - 1) // 2, checked=checked)
            print(rev, label, len(hits), "hits", f"{time.time() - t:.1f}s")
            for h in hits:
                print("   ", h)
    # 핵심 거리
    keys = {}
    for rev in ("v0", "final"):
        p = revb.model(rev)
        S = {q.name: revb.solid(q) for q in p}
        bel = [q for q in p if q.name == "용접 벨로즈"][0]
        keys[rev] = dict(
            jacket_bellows=dist(S["수랭 재킷"], revb.solid(bel)),
            screw_bellows=dist(S["볼스크루"], revb.solid(bel)),
        )
        plates = [revb.solid(q) for q in p if q.name == "레일 플레이트"]
        keys[rev]["plate_bellows"] = min(dist(x, revb.solid(bel)) for x in plates)
        posts = [revb.solid(q) for q in revb.model(rev, dx=10) if q.name == "챔버 지지 기둥"]
        st = [revb.solid(q) for q in revb.model(rev, dx=10) if q.name == "X 스테이지"][0]
        keys[rev]["stage_post_dx10"] = min(dist(st, x) for x in posts)
        ft = [q for q in revb.model(rev, dx=10) if q.name == "진공 피드스루"][0]
        fl = [revb.solid(q) for q in revb.model(rev, dx=10) if q.name == "챔버 바닥"]
        keys[rev]["feedthrough_floor_dx10"] = min(dist(revb.solid(ft), x) for x in fl)
        print(rev, {k: round(v, 2) for k, v in keys[rev].items()})
    # Z 스윕: 헤드(다이) ↔ 카메라, 암 ↔ 뚜껑, 벨로즈 길이
    sweep = []
    for dz in np.arange(0, 65.1, 2.5):
        row = dict(dz=float(dz))
        for rev in ("v0", "final"):
            p = revb.model(rev, dz=dz, cam_in=True)
            die = revb.solid([q for q in p if q.name == "다이 8×8"][0])
            cam = revb.solid([q for q in p if q.name == "2시야 카메라"][0])
            arm = revb.solid([q for q in p if q.name == "헤드 암"][0])
            lids = [revb.solid(q) for q in p if q.name == "챔버 뚜껑"]
            d1 = dist(die, cam) if die.intersect(cam).Volume() < 1e-6 else -die.intersect(cam).Volume() ** (1 / 3)
            vv = sum(arm.intersect(x).Volume() for x in lids)
            d2 = min(dist(arm, x) for x in lids) if vv < 1e-6 else -vv ** (1 / 3)
            bel = [q for q in p if q.name == "용접 벨로즈"][0]
            row[rev] = dict(die_cam=d1, arm_lid=d2, bellows_len=bel.length)
        sweep.append(row)
    res["keys"] = keys
    res["sweep"] = sweep
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "interference.json"), "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    run()
