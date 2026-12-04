# v1.0 — Cu–Cu 하이브리드 TC 본더 디지털 트윈 + SIL (기말 대체 프로젝트)

첨단패키징 기말 대체 프로젝트 최종 배포본입니다. 중간고사 장비 설계를 **디지털 트윈 + SIL 펌웨어 + HW 인터록 + 공정 시퀀서 + HMI** 폐루프로 고도화했습니다.

- 팀: 최인수 (SW · 제어 코어 · HMI · SIL 통합), 고민수 (HW · CAD · 도면 · 배선 · BOM · SIL 펌웨어)
- 코드 기준: 태그 `v1.0` (= `v1.0-rc3` + 배포 설정)

## 첨부 파일

| 파일 | 내용 |
|---|---|
| `CuHybridBonder_HMI_v1.0_win64.zip` | HMI 실행 파일. 압축을 풀고 `CuHybridBonder_HMI.exe` 실행 (파이썬 설치 불필요, Windows 10/11 64-bit) |
| `demo_v1.0_auto.mp4` | 시연 영상 3분 20초 (자막 포함): 정상 공정 → 비전 · 수율 → SR1 · SW · SR2 고장 → 통신 지연 |
| `CMP_01_control_safety.png` · `CMP_02_full_cycle.png` | 고도화 전후 비교 그림 |

## 고도화 요약 (중간 → 기말)

| 항목 | 중간고사 | 기말 v1.0 |
|---|---|---|
| 시스템 | 계산 · 스크립트를 각각 따로 | HMI → 시퀀서(10 ms) → SIL 펌웨어(1 ms) → HW 인터록 → 트윈 폐루프 |
| 공정 시퀀스 | 흐름도 (개념) | 8단계 자동 실행, 알람 · 복구 절차 포함 |
| 온도 오버슈트 | 2.8 °C (단순 모델) | 트윈 재현 21.3 °C → 개선 1.1 °C · 유지 ±0.41 °C |
| 통신 지연 | 13 ms 불안정 (계산 1회) | 8 ms 경고 A901 · 11 ms 가압 거부 A902 |
| 히터 폭주 최고 | 718 °C (서모스탯만) | 320 °C (TC2 한계 + 펌웨어 감시) |
| 안전 회로 | 신호 6개 직렬 → 릴레이 1개 | SR1 정지군 / SR2 가열 차단군 + K1·K2 감시 + 펌웨어 감시 |
| 검증 | 없음 | 자동 테스트 132개, HW 17/17, SIL 9/9, 시퀀서 11/11 |

자세한 표: `docs/upgrade_comparison.md` · 트러블슈팅 17건: `docs/troubleshooting.md` (Issue `[T01]`–`[T17]`)

## HMI 사용법 (요약)
1. 레시피 프리셋 **표준** → 배속 **60×** → **START** (30분 공정이 약 35초)
2. 고장 주입 버튼(10종, SR1 · SR2 · SW 표시) → **알람 확인** → **고장 원인 제거** → **RESET**
3. **비전 정렬** · **수율 예측** 탭에서 정렬 이력과 웨이퍼 맵 확인
4. 공정 로그: exe 옆 `logs/` 폴더 CSV

## 알려진 제한
- 교육용 디지털 트윈입니다. 실제 장비 제어용이 아닙니다.
- exe 는 Windows 64-bit 전용. 다른 OS 는 소스에서 `python -m software.hmi.main`
- 처음 실행할 때 Windows SmartScreen 경고가 나오면 **추가 정보 → 실행** (서명하지 않은 학생 프로젝트 빌드)

## 소스에서 실행
```bash
pip install -r requirements.txt
python -m pytest -q            # 132 passed
python -m software.hmi.main
```
