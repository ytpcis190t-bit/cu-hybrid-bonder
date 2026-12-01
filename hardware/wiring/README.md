# hardware/wiring — 배선도 · 하드와이어 안전 회로 (인터페이스 규약 8장)

담당: 고민수 (HW). 신호 이름은 `docs/interface_spec.md` 8장의 `IL_` 이름과 같습니다.
실물 제작 대신, 회로를 그대로 옮긴 논리 모델(`sim/hw_interlock.py`)을 SIL 루프에 넣어 동작을 확인합니다.

## 도면

| 도면 | 내용 |
|---|---|
| [WIR_01](WIR_01_전장블록도.png) | 전장 블록도: 전원 · 설정형 안전 릴레이(SR1 · SR2) · 히터/모터 드라이브 · 센서 · 제어기 · HMI |
| [WIR_02](WIR_02_안전회로.png) | 하드와이어 안전 회로: SR1 정지군 / SR2 가열 차단군 → K1 · K2 이중 차단 · Q3 가스 밸브 · STO |
| [RIG_03](RIG_03_배선핀맵.png) | 미니 리그 배선 · 핀맵 (`hardware/mini_rig/figs.py`로 생성) |

| 그룹 | 입력 (2채널 NC 직렬) | 동작 |
|---|---|---|
| SR1 정지군 | `IL_ESTOP` · `IL_DOOR`(도어 2개) · `IL_OVERLOAD` 90 N · SW 정지 요청 | 히터(K1 · K2) + Z 토크(STO, SBC 브레이크) + 가스 밸브(Q3) 차단 |
| SR2 가열 차단군 | `IL_OVERTEMP` 430 °C · `IL_COOLANT` 1 L/min · `IL_H2_LEAK` | 히터만 차단 (H₂ 누설은 가스도). Z는 살려 SW가 후퇴 · 냉각 |

SW 인터록 `IL_QTIME` · `IL_CAM_HEAD` · `IL_TOOL_HOT`과 SW 과하중 55 N · 과열 410 °C는 시퀀서 몫입니다.
임계값 근거는 `hardware/specs/hw_params.json`.

## SIL에 넣는 법

```python
import sys; sys.path.insert(0, "hardware/wiring/sim")
from hw_interlock import HwInterlock
hw = HwInterlock()
sensors = plant.step(dt_s=0.001, act=act)                    # 규약 7.2
act = firmware.tick(sensors, setpoint)
act, hw_status = hw.tick(sensors, act, reset=cmd_reset, sw_stop_request=stop_req)
# hw_status: interlocks {IL_xxx: OK/TRIP}, alarms [A001…], sr_stop_ok, sr_heat_ok, k_feedback_ok, sto_state
```

## 시험 (`sim/`)

```bash
python -m pytest hardware/wiring/sim -q          # 고장 주입 17건
python hardware/wiring/sim/safety_sim.py         # 과열 폭주 · 비상정지 타이밍 → sim/safety.json
python hardware/wiring/sim/figs_safety.py        # WIR_01 · WIR_02 · sim/SAF_01 · sim/SAF_02
```

| 시험 | 결과 |
|---|---|
| IL 6종 동작 (그룹별 차단 대상) · 55/90 N 2단 과하중 · SW 정지 요청 | 통과 |
| 자동 재기동 금지 · 원인 남은 리셋 거부 · 채널 불일치 · K1 용착 (리셋 거부, 비상정지 시 K2가 차단) | 통과 |
| 비상정지 응답: STO ≤ 26 ms · 히터 ≤ 37 ms | 통과 (17/17) |
| 과열 폭주 (MOSFET 단락 1 kW) — 바이메탈만 / + TC2 한계 제어기 / + SW 감시 | 710 / 458 / 304 °C |

열 모델은 중간 제출본의 2-노드 모델 값(AlN 9 J/K, 툴+다이 6 J/K, 1 kW → 400 °C 6.5 s)을 씁니다.
릴레이 · 접촉기 · 드라이브 응답 시간은 카탈로그 범위의 가정값입니다 (`hw_interlock.py` 상단).
