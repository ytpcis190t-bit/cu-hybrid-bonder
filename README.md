# 교육용 Cu–Cu 하이브리드 TC 본더 — 디지털 트윈 & SIL 제어 시스템

> 첨단패키징기술 기말대체 프로젝트 · 최인수 (제어 코어 · HMI) · 고민수 (HW · SIL 펌웨어)

## 1. 장비 개요 (기능 / 목적)
<!-- 담당: 고민수 -->
- 목적: (111) 배향 Cu의 표면 거칠기·산화막 관리를 통해 50 N 이하 저하중, 250 °C 저온에서 Cu–Cu 접합을 실습하는 교육용 장비
- 핵심 사양: 하중 1–50 N (운용 44 N) · 히터 최고 400 °C · 정렬 ±1 µm · 풋프린트 ≤ 600 mm · 진공 10⁻³ Torr
- 구성: 로드락 → 진공 본딩 챔버(N₂/H₂ 4 % 환원) → 2시야 비전 정렬 → AlN 펄스 가열 헤드 → HMI·인터록

## 2. 시스템 아키텍처
<!-- 담당: 최인수 — docs/diagrams/ 의 아키텍처 다이어그램 삽입 -->
```
HMI (레시피 · 그래프 · 탭)
   │
공정 시퀀스 상태머신 ── 인터록 / 에러 처리 ── 로그
   │
SIL 펌웨어 (고정 주기 제어 루프: 하중 1 ms · 온도 10 ms)
   │
디지털 트윈 플랜트 모델 (열 2-노드 · 접촉 강성 · 비전 · 수율)
```

## 3. 제어 로직 및 알고리즘
<!-- 담당: 최인수 -->
- 온도 루프: 모델 피드포워드 + PID
- 하중 루프: I-P 구조, 1 kHz
- 공정 시퀀스: 로드락 → 환원 → 정렬 → 가접합 → 배기 → 본딩 → 냉각
- 인터록: 과열 · 도어 · 과하중 · Q-time 초과 · 카메라 진입 중 헤드 하강 금지 · 툴 60 °C 이상 교체 잠금
- 비전: NCC 서브픽셀 피듀셜 검출 + 아핀 캘리브레이션
- 수율: Liu (2015) 식 (3) 기반 Monte Carlo

## 4. 고도화 내역 (중간고사 대비)
| 항목 | 중간고사 | 기말 | 근거 |
|---|---|---|---|
| | | | |

## 5. 트러블슈팅 로그
<!-- 담당: 고민수 — Issues 링크로 정리 -->
| # | 문제 | 원인 | 해결 | 결과 | Issue |
|---|---|---|---|---|---|
| | | | | | |

## 6. 실행 방법
저장소 최상위 폴더에서 실행합니다.
```bash
pip install -r requirements.txt
python -m pytest software/tests -q     # 전체 시험
python -m simulation.digital_twin      # 열·하중·온도 루프 결과 → control_results.png
python -m software.yield_sim           # 수율 데모 시나리오 → wafermaps.png
python -m software.hmi.main            # HMI 실행 (장비: 임시 대역)
python -m software.hmi.main --backend sil   # SIL 펌웨어 완성 후
```

### HMI 사용법
1. 왼쪽 **레시피** 에서 프리셋 선택 (표준 / 불량 유도 Rq 4.0 nm / 불량 유도 ΔT 20 K / 고온 300 °C / 빠른 시험)
2. 위쪽 **배속** 60× → **START** (표준 30 min 공정이 실제 약 35 s)
3. 공정 중 오른쪽 **데모: 고장 주입** 버튼으로 인터록 시연 → **알람 확인** → (원인 해소) → **RESET**
4. 공정 로그는 `logs/` 폴더에 CSV 로 저장

## 7. 저장소 구조
```
docs/         보고서 · 다이어그램
hardware/     CAD · 2D 도면 · 배선도·인터록 회로도 · BOM
software/     control · hmi · vision · yield_sim · firmware_sil · tests
simulation/   디지털 트윈 파일 · 시뮬레이션 영상(대용량은 Release)
midterm/      중간고사 원본 자료
```

## 8. 참고문헌
- Liu et al., Sci. Rep. (2015) — 저온 Cu–Cu 직접 접합
- Huang et al., Nanomaterials 13, 2490 (2023)
- Rebhan & Hingerl, J. Appl. Phys. 118, 135301 (2015)
