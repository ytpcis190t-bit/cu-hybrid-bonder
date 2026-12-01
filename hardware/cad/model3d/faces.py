import sys, cadquery as cq
from collections import Counter
a = cq.importers.importStep(sys.argv[1])
solids = a.solids().vals()
want = sys.argv[2:]
for s in solids:
    bb = s.BoundingBox()
    key = f"{bb.xmin:.0f},{bb.ymin:.0f},{bb.zmin:.0f}"
    if want and not any(w == key for w in want): continue
    print("SOLID", key, f"{bb.xmax:.1f},{bb.ymax:.1f},{bb.zmax:.1f}", round(s.Volume(),1), len(s.Faces()))
    for f in s.Faces():
        fb = f.BoundingBox(); t = f.geomType()
        extra = ""
        if t == "CYLINDER":
            extra = f"r={f._geomAdaptor().Cylinder().Radius():.3f}"
        if t == "SPHERE":
            extra = f"r={f._geomAdaptor().Sphere().Radius():.3f}"
        print(f"   {t:8s} A={f.Area():9.2f} x[{fb.xmin:.2f},{fb.xmax:.2f}] y[{fb.ymin:.2f},{fb.ymax:.2f}] z[{fb.zmin:.2f},{fb.zmax:.2f}] {extra}")
