"""원본 STEP 과 재구성 STEP 의 부품별 바운딩 박스 · 부피 · 면 수 비교"""
import sys
from inspect_step import parts
a = {n: (b, v, f) for n, b, v, f in parts(sys.argv[1])}
b = {n: (bb, v, f) for n, bb, v, f in parts(sys.argv[2])}
ok = 0
for n in a:
    if n not in b:
        print(f"{n:20s} 없음"); continue
    (ba, va, fa), (bb, vb, fb) = a[n], b[n]
    db = max(abs(x - y) for x, y in zip(ba, bb)); dv = abs(va - vb) / va * 100
    good = db < 0.05 and dv < 0.05 and fa == fb
    ok += good
    print(f"{n:20s} bbox차 {db:6.3f}  부피 {va:12.1f} / {vb:12.1f} ({dv:6.3f} %)  면 {fa:3d}/{fb:3d}  {'일치' if good else '차이'}")
print(f"\n일치 {ok}/{len(a)}")
