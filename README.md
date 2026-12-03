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
| 자동 테스트 | 0개 | 132개 | pytest |

## 5. 트러블슈팅 로그
문제 17건 (중간 설계 T01–T05 · 기말 SW 개발 T06–T08 · SIL 통합 T09–T15 · 코드 동결 점검 T16–T17). 자세한 내용: [`docs/troubleshooting.md`](docs/troubleshooting.md), 각 번호를 누르면 Issue로 이동.

| # | 문제 | 원인 | 해결 | 결과 |
|---|---|---|---|---|
| [T01](../../issues?q=is%3Aissue+T01) | 히터 승온 느려 400 °C 미달 | Cu 블록 열용량 474 J/K | AlN 펄스 히터 · 소형 툴 (15 J/K) | 400 °C 6.5 s (트윈 5.9 s) |
| [T02](../../issues?q=is%3Aissue+T02) | 갠트리 고유진동수 93 Hz | 칼럼 간격 680 mm | 470 mm + 리브 보강 | 240 Hz |
| [T03](../../issues?q=is%3Aissue+T03) | 하중 루프 10 ms PI 발산 | 샘플 · 지연 대비 위상 여유 부족 | 1 ms I-P + 램프 | 지연 12 ms까지 안정 |
| [T04](../../issues?q=is%3Aissue+T04) | 진공 중 진공 흡착 불가 | 압력차 소실 | 정전 척 + 상압 가접합 후 배기 | 시퀀서 순서 반영 |
| [T05](../../issues?q=is%3Aissue+T05) | 홀더 핀 400 °C 고착 | SUS 열팽창 → 간섭 −6.7 µm | Ti 핀 | 틈 +2.8 µm |
| [T06](../../issues?q=is%3Aissue+T06) | 트윈 온도 오버슈트 21 °C | 열전대 지연 동안 과가열 | 궤적 감속 + 2자유도 PID | 1.1 °C · ±0.41 °C |
| [T07](../../issues?q=is%3Aissue+T07) | 비전 오차 계단형 양자화 | 합성 영상 슈퍼샘플링 | erf 해석 렌더링 | 99.7 % < 50 nm |
| [T08](../../issues?q=is%3Aissue+T08) | HMI 데모 수율 0 % · 로그 폭주 | 2분 레시피 · 매번 기록 | 30분 + 60× + 조건부 빨리감기 | 35 s 시연 |
| [T09](../../issues?q=is%3Aissue+T09) | 가접합 6.52 N 오버슈트 | 접촉 기준 1.0 vs 0.3 N | 0.3 N 통일 + 즉시 인계 | 5.01 N |
| [T10](../../issues?q=is%3Aissue+T10) | 정렬 단계 정지 | 플랜트 카메라 기구 없음 | camera_in + 카메라 기구 | 공정 DONE |
| [T11](../../issues?q=is%3Aissue+T11) | 재환원 때 진공 유지 | 벤트 모델 없음 | 가스 투입 시 벤트 | 재환원 통과 |
| [T12](../../issues?q=is%3Aissue+T12) | A010 뒤 SR1 리셋 실패 | 리셋 펄스가 정지 요청 해제보다 먼저 | 지연 후 리셋 펄스 | 복구 1.1 s |
| [T13](../../issues?q=is%3Aissue+T13) | 사건성 알람 뒤 RESET 불가 | 원인 남음 상태 유지 | 확인만으로 해소 | 11/11 |
| [T14](../../issues?q=is%3Aissue+T14) | 확인 후 알람 재발생 | 중복 판정이 확인 전만 봄 | 원인 남으면 1건 유지 | RESET 정상 |
| [T15](../../issues?q=is%3Aissue+T15) | hw_params.json 누락 | 웹 업로드 PR에서 빠짐 | 복원 → 원본 교체 | 127 테스트 통과 |
| [T16](../../issues?q=is%3Aissue+T16) | 래치 알람 확인 후 RESET 거부 | 확인한 알람이 매 틱 새로 쌓임 | 래치 1회당 알람 1건 | 확인 1회로 복구 |
| [T17](../../issues?q=is%3Aissue+T17) | RESET 직후 A010 재발생 | 통신 지연 동안 남은 옛 상태 | 알람 기억을 RESET 때 비우지 않음 | 복구 후 대기 유지 |

## 6. 실행 방법
저장소 최상위 폴더에서 실행합니다.
```bash
pip install -r requirements.txt
python -m pytest -q                    # 전체 시험 132개 (SW 115 + HW 인터록 17), 약 3분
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

### 배포본 (파이썬 없이 실행)
- [Releases](../../releases) 에서 `CuHybridBonder_HMI_v1.0_win64.zip` 을 받아 압축을 풀고 `CuHybridBonder_HMI.exe` 실행 (Windows 10/11 64-bit). 공정 로그는 exe 옆 `logs/` 에 저장
- 직접 만들기 (Windows, 저장소 최상위 폴더):
  ```bash
  pip install pyinstaller
  pyinstaller tools/hmi.spec --noconfirm     # → dist/CuHybridBonder_HMI/CuHybridBonder_HMI.exe
  ```
- 시연 영상 자동 녹화: `python tools/record_demo.py` (ffmpeg 필요, 자막 포함 · 음성 없음)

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
