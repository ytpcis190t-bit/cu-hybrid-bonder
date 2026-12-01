"""Rev.B 최종 재모델링 형상을 STEP 조립체로 내보낸다.

결과: step/RevB_final_remodel.step  (부품마다 이름 · 색 유지)
실행: python export_step.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cadquery as cq  # noqa: E402
import revb  # noqa: E402

STP = os.path.join(HERE, "step")


def assembly(parts, name):
    A = cq.Assembly(name=name)
    for i, p in enumerate(parts):
        col = revb.C[p.col] if isinstance(p.col, str) else p.col
        A.add(revb.solid(p), name=f"{i:03d}_P{p.no}_{p.name}", color=cq.Color(*col, 1.0))
    return A


if __name__ == "__main__":
    os.makedirs(STP, exist_ok=True)
    parts = revb.model("final")
    path = os.path.join(STP, "RevB_final_remodel.step")
    assembly(parts, "TC_bonder_RevB_final").save(path)
    print(f"{len(parts)} parts -> {path}")
