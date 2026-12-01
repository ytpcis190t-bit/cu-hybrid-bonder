# hardware/bom — 부품 구성표 (BOM)

담당: 고민수 (HW). CSV는 UTF-8(BOM 포함)이라 엑셀에서 바로 열립니다.

| 파일 | 대상 | 합계 | 출처 |
|---|---|---|---|
| [equipment_bom.csv](equipment_bom.csv) | 교육용 TC 본더 본체 (5개 구분) | 약 4,760만 원 (IR 카메라 제외 약 3,900만 원) | 중간 제출 28쪽 · 팀 개략 견적 |
| [control_cabinet_CP-1_bom.csv](control_cabinet_CP-1_bom.csv) | 제어반 CP-1 (18품목, 도면 CAD_11 부품 번호 25~42) | 수량만 (견적 전) | `hardware/cad/cabinet.py` `BOM_C` |
| [mini_rig_bom.csv](mini_rig_bom.csv) | 미니 실측 리그 (20품목) | 361,000원 | `hardware/mini_rig/rig.py` `BOM_R` |

- 견적은 2026년 국내 카탈로그 · 유통가 수준의 개략 추정이며 부가세 별도입니다. 실제 구매 전에 재견적이 필요합니다.
- 장비 본체 합계 = 소계 4,330만 원 + 기타 · 배선 · 커버 10 %.
- 제어반 BOM은 CAD 부품 번호와 같은 번호를 씁니다. 배선 연결은 `hardware/wiring/`을 참고하세요.
