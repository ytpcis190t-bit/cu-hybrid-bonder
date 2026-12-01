# hardware/cad — 3D 형상 · 재모델링 · 간섭 해석 · 제어반

담당: 고민수 (HW). 도면 PNG는 `../drawings/`, 배선도는 `../wiring/`에 있습니다.

## 파일

| 파일 | 내용 |
|---|---|
| `cad.py` | 중간 제출 장비 형상 (CAD_01~07의 기준 치수) |
| `revb.py` | Rev.B 최종 치수 재모델링 (부품 78개, `model("v0")` 1차안 / `model("final")` 최종안) |
| `interference.py` | 5개 자세(대기 · 카메라 삽입 · 하강 65 mm · XY ±10 mm) 정적 간섭 + 스트로크 스윕 |
| `cabinet.py` · `cabinet_check.py` | 제어반 CP-1 형상 (142 솔리드, BOM 18품목)과 문 개폐 · 장비 동작 간섭 검사 |
| `export_step.py` | Rev.B 최종안을 STEP 조립체로 내보내기 |
| `export_dxf.py` | STEP 모델 → 1:1 투영 DXF (3면도 · 단면 · 부품도) → `../drawings/dxf_모델투영_1대1/` |
| `mpl2dxf.py` | 도면 스크립트를 실행하며 PNG와 같은 DXF도 저장 (`python mpl2dxf.py ../drawings/dxf sheets_b.py`) |
| `sheet.py` · `sheets*.py` · `draft.py` · `safety.py` · `vision.py` | 도면 생성 (`../drawings/`에 PNG 저장) |
| `render/` | 도면용 3D 기본 도형 · 깊이 비교 래스터라이저 (`r3d.py`, `zbuf.py`) |
| `model3d/` | 중간 제출 STEP(부품 19개) 재작성 CadQuery 코드와 STEP 비교 도구 |
| `step/` | STEP 파일 (Git LFS) |
| `checks/` | 간섭 검사 결과 JSON |

## 실행

```bash
cd hardware/cad
python sheets.py; python draft.py; python safety.py; python vision.py   # CAD_01~07 (중간)
python interference.py && python sheets_b.py                           # 간섭 해석 → CAD_08~10 · IF_01~02
python cabinet_check.py && python sheets_c.py                          # 제어반 → CAD_11 · STEP 2개
python export_step.py                                                  # step/RevB_final_remodel.step
python model3d/tc_bonder_revb.py out.step                              # 중간 STEP 재생성
python model3d/compare.py step/TC_Bonder_Rev-B_rebuilt.step out.step   # 부품별 비교
```

필요: numpy, matplotlib, cadquery (OCP 포함). CadQuery는 `pip install cadquery`.

## 검증 결과 (`checks/`)

| 검사 | 1차안 (v0) | 최종안 |
|---|---|---|
| 5개 자세 정적 간섭 | 2 · 2 · 7 · 8 · 8건 | 0건 (5개 자세 모두) |
| 레일 플레이트 ↔ 벨로즈 | 접촉 (틈 0) | 틈 10.3 mm |
| 볼스크루 ↔ 벨로즈 | 7.0 mm | 12.2 mm |
| 피드스루 ↔ 챔버 바닥 (XY 10 mm 이동) | 0 mm | 5.0 mm |
| 벨로즈 자유장 (접합 시) | 46 mm (스트로크 65보다 짧음) | 98 mm → 접합 시 33 mm |
| 제어반 CP-1 문 0~105° · 장비 5개 자세 | — | 간섭 0건, 장비와 최소 22.6 mm |

`model3d/`의 재작성 STEP은 중간 제출본과 부품 19개 모두 바운딩 박스 · 부피 · 면 수가 일치합니다 (`compare.py`).
