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
HMI (레시피 · 그래프 · 비전 · 수율 탭)                         software/hmi
   │ 명령 · 상태 (50 ms)
공정 시퀀서 (10 단계 · 인터록 판정 · 알람 · 로그, 10 ms)        software/control
   │ Setpoint ▼   ▲ Sensors · FirmwareStatus
SilBackend ── 통신 지연 5 ms ──────────────────────────────── software/firmware_sil/backend.py
   ├ SIL 펌웨어 (하중 1 ms I-P · 온도 10 ms FF+PID · 감시 5종)   software/firmware_sil/firmware.py
   ├ HW 인터록 (SR1 정지군 · SR2 가열 차단군, 배선)             hardware/wiring/sim/hw_interlock.py
   └ 디지털 트윈 플랜트 (열 · Z축 · 로드셀 · 챔버 · 카메라)       simulation/digital_twin/plant.py
비전 정렬 software/vision · 수율 예측 software/yield_sim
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
자세한 표와 그림: [`docs/upgrade_comparison.md`](docs/upgrade_comparison.md) (`python -m simulation.compare`로 다시 생성)

| 항목 | 중간고사 | 기말 | 근거 |
|---|---|---|---|
| 시스템 | 계산 · 스크립트를 각각 따로 | HMI → 시퀀서 → SIL 펌웨어 → HW 인터록 → 트윈 폐루프 | 2장 |
| 공정 시퀀스 | 흐름도 (개념) | 8단계 자동 실행, 1 사이클 알람 0건 | CMP_02 |
| 온도 오버슈트 | 2.8 °C (단순 모델) | 트윈 재현 21.3 °C → 개선 1.1 °C · 유지 ±0.41 °C | CMP_01 ① |
| 통신 지연 | 13 ms 불안정 (계산 1회) | 8 ms 경고 · 11 ms 가압 거부 규칙 | CMP_01 ② |
| 히터 폭주 최고 | 718 °C (서모스탯만) | 320 °C (TC2 한계 + 펌웨어 감시) | CMP_01 ③ |
| 고장 시험 | 없음 | HW 17/17 · SIL 9/9 · 시퀀서 11/11 | sil_crosscheck |
| 자동 테스트 | 0개 | 127개 | pytest |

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
python -m simulation.sil sil_out       # SIL: 본딩 사이클 · 통신 지연 · 교차 확인 9건 · 폭주 보호 (그림 5장)
python -m simulation.sil.sequencer_check   # 시퀀서 연결 교차 확인 11건 + 복구 절차
python -m simulation.compare           # 고도화 전후 비교 그림 2장 + 공정 1 사이클 (docs/upgrade_comparison.md)
python -m software.hmi.main            # HMI (SIL 펌웨어 + HW 인터록, 통신 지연 5 ms)
python -m software.hmi.main --delay-ms 12  # 통신 지연 시연 (8 ms 초과 A901, 11 ms 초과 A902)
```

### HMI 사용법
1. 왼쪽 **레시피** 에서 프리셋 선택 (표준 / 불량 유도 Rq 4.0 nm / 불량 유도 ΔT 20 K / 고온 300 °C / 빠른 시험)
2. 위쪽 **배속** 60× → **START** (표준 30 min 공정이 실제 약 35 s)
3. 공정 중 오른쪽 **데모: 고장 주입** 버튼(10종, 버튼에 담당 계층 SR1 · SR2 · SW 표시)으로 인터록 시연 → **알람 확인** → **고장 원인 제거** → **RESET**
4. **비전 정렬** 탭: 상·하부 L/R 마크 영상과 NCC 검출 위치, 정렬 시도 이력(Δx–Δy 산점도, ±1 µm 허용 범위), 아핀 캘리브레이션 품질
5. **수율 예측** 탭: 웨이퍼 맵(판정 / 접합 면적률), Rq·본딩 시간에 따른 수율 곡선과 현재 레시피 위치
6. 공정 로그는 `logs/` 폴더에 CSV 로 저장

## 7. 저장소 구조
```
docs/         보고서 · 다이어그램
hardware/     CAD · 2D 도면 · 배선도·인터록 회로도 · BOM · specs/hw_params.json (HW 사양값)
software/     control · hmi · vision · yield_sim · firmware_sil · tests
simulation/   digital_twin (플랜트) · sil (SIL 시나리오 · 교차 확인) · 영상(대용량은 Release)
midterm/      중간고사 원본 자료
```

## 8. 참고문헌
- Liu et al., Sci. Rep. (2015) — 저온 Cu–Cu 직접 접합
- Huang et al., Nanomaterials 13, 2490 (2023)
- Rebhan & Hingerl, J. Appl. Phys. 118, 135301 (2015)
