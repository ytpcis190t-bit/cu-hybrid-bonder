# hardware/drawings — 2D 도면 · 간섭 해석 그림

담당: 고민수 (HW). 모든 도면은 `hardware/cad/`의 스크립트로 다시 만들 수 있습니다 (실행법은 `hardware/cad/README.md`).

## 중간 제출 (Rev.A 치수)

| 도면 | 내용 | 생성 |
|---|---|---|
| [CAD_01](CAD_01_렌더링_조립도.png) | 렌더링 조립도 · 부품표 | `sheets.py` |
| [CAD_02](CAD_02_3면도.png) | 3면도 · 풋프린트 | `sheets.py` |
| [CAD_03](CAD_03_단면도_A-A.png) | 단면도 A-A (헤드 · 챔버) | `sheets.py` |
| [CAD_04](CAD_04_부품도_히터블록.png) | 부품도 · AlN 히터 블록 | `draft.py` |
| [CAD_05](CAD_05_부품도_본딩툴.png) | 부품도 · 본딩 툴 | `draft.py` |
| [CAD_06](CAD_06_안전설계.png) | 안전 설계 · 위험원 13개 | `safety.py` |
| [CAD_07](CAD_07_비전제어.png) | 비전 · 제어 구성 | `vision.py` |

## 기말 고도화 (Rev.B 최종 치수)

| 도면 | 내용 | 생성 |
|---|---|---|
| [CAD_08](CAD_08_RevB_조립도.png) | Rev.B 조립도 (진공 챔버 · ESC · AlN 헤드 · 벨로즈) | `sheets_b.py` |
| [CAD_09](CAD_09_RevB_3면도.png) | Rev.B 3면도 | `sheets_b.py` |
| [CAD_10](CAD_10_헤드적층.png) | 헤드 적층 64 mm · 스트로크 65 mm | `sheets_b.py` |
| [CAD_11](CAD_11_제어반배치.png) | 제어반 CP-1 배치 · BOM | `sheets_c.py` |
| [IF_01](IF_01_정적간섭.png) | 정적 간섭: 1차안 → 최종안 (5개 자세) | `sheets_b.py` |
| [IF_02](IF_02_동작간섭.png) | 동작 간섭: 하강 스트로크 스윕 | `sheets_b.py` |

미니 리그 도면(RIG_01 · RIG_02)은 `hardware/mini_rig/`, 배선도(WIR_01 · WIR_02 · RIG_03)는 `hardware/wiring/`에 있습니다.

## CAD 파일 (DXF)

| 폴더 | 내용 |
|---|---|
| `dxf/` | 위 도면(+ RIG · WIR · SAF)을 PNG와 같은 배치 · 글자 · 치수 표기 그대로 DXF로 (선 · 글자 · 표는 벡터, 3D 음영 렌더는 같은 폴더 `*_imgN.png` 연결 — 함께 받아서 열 것). `hardware/cad/mpl2dxf.py`로 생성 |
| `dxf_모델투영_1대1/` | STEP 3D 모델을 은선 처리해 만든 3면도 · 단면 · 부품도 (모델 좌표 1:1, 레이어 OUTLINE · HIDDEN · SECTION). `hardware/cad/export_dxf.py`로 생성 |
