# 인터페이스 규약 (Interface Specification)

| 항목 | 내용 |
|---|---|
| 문서 버전 | v0.6 (통합: 최인수 v0.5 시퀀서·HMI + 고민수 v0.4 HW 답변·SIL 펌웨어) |
| 작성 | 최인수 (제어 코어 · HMI) · 고민수 (HW · SIL 펌웨어) |
| 검토 | 고민수: 7·8장 (펌웨어 · HW 인터록) / 최인수: 4–6장 (명령 · 상태 · 시퀀스) |
| 근거 | 중간고사 설계 발표 (본딩 조건 9·14쪽, 히터 18쪽, 비전 21–22쪽, 제어 23–24쪽, 안전 26쪽) |

> `[확인]` 표시는 고민수가 하드웨어 사양을 기준으로 값을 확정해야 하는 항목입니다. v0.2에서 HW 값으로 채웠고, HW로 정할 수 없는 값은 `[가정]`으로 남겼습니다.
> HW 값의 근거와 기계가 읽을 수 있는 형태는 `hardware/specs/hw_params.json`에 있습니다.
> 이 문서를 바꿀 때는 버전을 올리고 PR로 상대 승인을 받습니다.

---

## 1. 목적과 범위
디지털 트윈과 SIL(Software-in-the-Loop) 방식으로 구현하는 Cu–Cu 하이브리드 TC 본더에서, 소프트웨어 모듈 사이와 HW–SW 사이에 주고받는 데이터를 정의한다. 각 모듈을 따로 개발하고 나중에 그대로 연결할 수 있게 하는 것이 목적이다.

## 2. 시스템 계층

```
┌──────────────────────────────┐
│ HMI (software/hmi)           │  레시피 입력 · 그래프 · 탭 · 알람 표시
└──────────────┬───────────────┘
      명령 (4장) │ ▲ 상태 (5장), 20 Hz
┌──────────────▼───────────────┐
│ 공정 시퀀서 (software/control)│  상태머신 (6장) · 인터록 (8장) · 로그 (9장)
└──────────────┬───────────────┘
   설정값 (7.1) │ ▲ 측정값 · 펌웨어 상태
┌──────────────▼───────────────┐
│ SIL 펌웨어 (software/firmware_sil) │  하중 루프 1 ms · 온도 루프 10 ms
└──────────────┬───────────────┘
   구동 출력 (7.3) │ ▲ 센서 입력 (7.3)
┌──────────────▼───────────────┐
│ 디지털 트윈 플랜트 모델 (simulation/digital_twin) │  열 2-노드 · 접촉 강성 · 진공 · 가스
└──────────────────────────────┘
   비전 (software/vision), 수율 (software/yield_sim)은 시퀀서가 필요할 때 호출
```

## 3. 공통 규칙

### 3.1 단위
| 물리량 | 단위 | 변수 접미사 예 |
|---|---|---|
| 온도 | °C | `t_tool_c` |
| 하중 | N | `force_n` |
| 위치·변위 | µm (Z축은 mm) | `dx_um`, `z_mm` |
| 각도 | ° | `dtheta_deg` |
| 시간 | s (레시피 접합 시간만 min) | `t_elapsed_s`, `bond_time_min` |
| 압력 | Torr | `p_chamber_torr` |
| 유량 | L/min | `coolant_lpm` |
| 비율 | 0–1 | `heater_duty` |
| 거칠기 | nm | `rq_nm` |

### 3.2 이름 규칙
- 변수와 필드: `snake_case`
- 상태머신 단계: `UPPER_SNAKE` (예: `PUMPDOWN`)
- 인터록 신호: `IL_` 접두사 (예: `IL_OVERTEMP`). **HW 회로도의 신호 이름과 반드시 같게 쓴다.**
- 알람 코드: `A###` (8.2)

### 3.3 시간 배속
- 실제 접합 시간(30 min)을 데모에서 그대로 기다릴 수 없으므로 `sim_speed`(1×, 10×, 60×)를 둔다.
- 배속은 **화면 표시 속도만** 바꾼다. 플랜트와 펌웨어는 항상 1 ms 기본 틱으로 계산하므로 제어 결과는 배속과 무관하다.
- 1 ms 계산이 배속을 따라가지 못하면, **정상상태 유지 구간**(환원 유지·본딩 유지 중 온도 ±2 °C, 하중 ±1 N 이내)만 빨리감기한다. 단계가 끝나기 2 s 전부터는 다시 1 ms 로 계산하고, 빨리감기한 시간은 공정 로그에 이벤트로 남긴다.

---

## 4. HMI → 공정 시퀀서 (명령)

### 4.1 레시피 `Recipe`
| 필드 | 의미 | 기본값 | 허용 범위 | 근거 |
|---|---|---|---|---|
| `bond_temp_c` | 본딩 온도 | 250 | 25–400 | KPI 400 °C, Liu 조건 |
| `bond_force_n` | 본딩 하중 | 44 | 1–50 | 0.69 MPa × 8×8 mm, KPI 1–50 N |
| `bond_time_min` | 본딩 유지 시간 | 30 | 1–120 | Liu 10–60 min |
| `tack_force_n` | 가접합 하중 | 5 | 1–10 | 설계 9쪽 |
| `reduce_temp_c` | 환원 온도 | 150 | 150–250 | 설계 9쪽, DOE 시작점 |
| `reduce_time_s` | 환원 유지 시간 | 120 | 30–600 | `[가정]` 팀 가정 — HW로 확정 불가, 문헌 확인 필요 |
| `qtime_limit_min` | Q-time 한계 | 10 | 1–30 | 설계 9쪽 |
| `rq_nm` | 시편 거칠기 (수율 모델 입력) | 2.5 | 1.0–12.0 | CMP 입고 기준 |
| `f111` | (111) 배향 비율 | 0.97 | 0.2–1.0 | Liu Table |
| `delta_t_tool_chuck_k` | 툴–척 온도차 (불량 유도용) | 0 | 0–30 | 설계 7쪽 |
| `cool_target_c` | 냉각 종료 온도 | 100 | 60–150 | 설계 18쪽 |

- 범위를 벗어난 값은 HMI에서 입력을 막고, 시퀀서에서도 한 번 더 검사한다 (검사 실패 시 `A101`).

### 4.2 명령 `Command`
| 명령 | 허용 단계 | 동작 |
|---|---|---|
| `LOAD_RECIPE(recipe)` | `IDLE`, `DONE` | 레시피 검사 후 저장 (범위 오류 시 `A101`) |
| `START` | `IDLE`, `DONE` | 시퀀스 시작 (`LOADLOCK_PURGE`로) |
| `PAUSE` / `RESUME` | `LOADLOCK_PURGE`, `REDUCTION`, `ALIGN` | 단계 타이머 정지 · 재개 (Q-time 은 물리 시간이라 계속 흐름) |
| `STOP` | 진행 중 단계 | 안전 정지: 하중 해제 → `COOL` → `UNLOAD` → `IDLE` (수율 계산 안 함) |
| `ESTOP` | 전체 | 즉시 정지: 히터 차단, Z 정지 → `FAULT` |
| `ACK_ALARM(code)` | 전체 | 알람 확인. 확인 뒤에도 원인이 남아 있으면 같은 알람을 유지한다 (새로 쌓지 않음) |
| `RESET` | `FAULT` | FAULT 알람이 모두 확인되고, 인터록 원인(HW 입력 · 센서 조건)이 사라졌을 때만 `IDLE`로. 이어서 펌웨어 감시 래치 해제 → (통신 지연 뒤) 안전 릴레이 리셋 펄스 |
| `SET_SIM_SPEED(x)` | 전체 | 1, 10, 60 중 하나 |
| `INJECT_FAULT(name)` | 전체 (데모 모드) | 데모용 고장 주입: `door_open`, `estop`, `overload_sw`(58 N), `overload`(104 N), `coolant_low`, `h2_leak`, `tc_drift`, `heater_short`(= `overtemp`), `cam_in`, `qtime_delay` |
| `CLEAR_FAULTS` | 전체 (데모 모드) | 주입한 고장 원인 제거 (도어 닫기, 냉각수 복구 …). 안전 릴레이는 `RESET` 전까지 꺼진 채 |
| `TOOL_CHANGE` | `IDLE`, `DONE`, `FAULT` | 툴 60 °C 미만일 때만 허용, 아니면 `A009` |

허용되지 않는 단계에서 받은 명령은 거부하고 `A102`(WARN)를 남긴다.

---

## 5. 공정 시퀀서 → HMI (상태)

### 5.1 상태 `ProcessState` (20 Hz, 50 ms마다)
| 필드 | 의미 |
|---|---|
| `t_s` | 시퀀스 시작 후 경과 시간 (시뮬레이션 시간) |
| `step` | 현재 단계 (6장) |
| `step_progress` | 현재 단계 진행률 0–1 |
| `t_tool_c`, `t_chuck_c` | 툴·척 온도 (열전대 측정값) |
| `t_set_c` | 온도 설정값 |
| `force_n`, `force_set_n` | 하중 측정값 · 설정값 |
| `z_mm` | 헤드 Z 위치 (원점: 상한) |
| `p_chamber_torr` | 챔버 압력 |
| `gas_mode` | `N2_PURGE` / `N2H2_4PCT` / `VACUUM` / `OFF` |
| `qtime_elapsed_s` | 환원 종료 후 경과 시간 |
| `align` | 정렬 결과 `{dx_um, dy_um, dtheta_deg, ok}` |
| `interlocks` | 인터록별 상태 `{IL_xxx: "OK" / "TRIP"}` |
| `alarms` | 활성 알람 목록 `[{code, level, msg, t_s}]` |
| `yield_pred` | 공정 종료 후 수율 예측 결과 (`software/yield_sim` 호출 결과) |
| `paused`, `sim_speed`, `recipe`, `message` | 일시정지 여부, 배속, 현재 레시피, 화면 안내 문구 |

---

## 6. 공정 시퀀스 단계 정의

| 단계 | 하는 일 | 진입 조건 | 종료 조건 | 시간 초과 시 |
|---|---|---|---|---|
| `IDLE` | 대기 | 시작 / `RESET` | `START` | — |
| `LOADLOCK_PURGE` | 로드락 N₂ 퍼지, 시편 투입 | `START` | 퍼지 30 s 경과 `[가정]` 로드락 약 1 L · N₂ 10 L/min → 체적 3회 교환 18 s + 여유 | — |
| `REDUCTION` | 챔버 N₂/H₂ 4 %, 상압에서 `reduce_temp_c`까지 가열·유지 | 퍼지 완료 | 유지 시간 경과 → Q-time 타이머 시작 | `A201` |
| `ALIGN` | 비전 NCC 검출 + 아핀 보정, XYθ 보정 | 환원 완료 | 오차 ≤ ±1 µm | 3회 실패 시 `A301` |
| `TACK` | 상압에서 `tack_force_n`으로 가접합: 빠른 접근(접촉 높이 −0.1 mm) → 20 µm/s 접촉 탐색(0.3 N 감지) → `FORCE_CTRL` 인계 → 하중 램프 0.5 s | 정렬 OK | 하중 도달 후 2 s 유지 | 탐색 `A303`, 하중 `A302` |
| `PUMPDOWN` | 가스 차단, 10⁻³ Torr까지 배기 | 가접합 완료 | `p_chamber_torr` ≤ 1×10⁻³ (예상 약 133 s, 7.3) | 300 s 초과 시 `A401` |
| `BOND` | `bond_temp_c`까지 승온, `bond_force_n` 가압(램프 0.5 s), 유지 | 배기 완료 | 목표 온도 도달 후 `bond_time_min` 경과 | 승온 `A202` |
| `COOL` | 히터 OFF, N₂ 냉각 채널 ON, 하중 해제 | 본딩 완료 / `STOP` | `t_tool_c` ≤ `cool_target_c` | `A501` |
| `UNLOAD` | Z 상한 후퇴, 수율 예측 실행 | 냉각 완료 | 완료 | — |
| `DONE` | 결과 표시 | 언로드 완료 | 다음 `START` | — |
| `FAULT` | 펌웨어 `SAFE` 모드 (히터 OFF, 가압 중이었으면 0.5 mm 후퇴, N₂ 냉각 ON, 카메라 후퇴). HW 인터록이면 안전 릴레이가 히터 · (SR1 은 STO · 가스까지) 차단 | 인터록 작동 / `ESTOP` / 시간 초과 | `ACK_ALARM` + 원인 제거 + `RESET` | — |

- Q-time은 `REDUCTION` 종료부터 `BOND` 시작까지 잰다. 한계를 넘으면 `A007`(WARN)과 함께 헤드를 올리고 `REDUCTION`부터 다시 한다. 한 공정에서 두 번째로 넘으면 `A903`(FAULT).
- 툴과 척은 같은 온도로 양면 가열한다. `delta_t_tool_chuck_k`가 0이 아니면 척 설정값만 그만큼 낮춰 불량을 유도한다.

---

## 7. SIL 펌웨어 ↔ 디지털 트윈 플랜트

### 7.1 시퀀서 → 펌웨어 (설정값)
| 필드 | 의미 |
|---|---|
| `mode` | `IDLE` / `TEMP_ONLY` / `FORCE_CTRL` / `POSITION` / `SAFE` |
| `t_set_c` | 툴 온도 설정값 |
| `t_chuck_set_c` | 척 온도 설정값 |
| `force_set_n` | 하중 설정값 |
| `z_set_mm` | 위치 모드에서 Z 목표 |
| `gas_mode`, `pump_on`, `coolant_n2_on` | 가스·진공·냉각 명령 |
| `camera_in` | 2시야 카메라 진입 명령 (펌웨어가 `SAFE` · 감시 작동 시 후퇴시킴) |

모드별 펌웨어 동작: `IDLE` 히터 OFF·Z 정지 / `TEMP_ONLY` 온도 루프·Z 정지 / `POSITION` Z 위치 제어 / `FORCE_CTRL` 하중 루프 (진입 시 하중이 접촉 기준의 절반 이상이면 즉시 무충격 인계, 아니면 0.5 mm/s 로 접촉 탐색) / `SAFE` 히터 OFF·(가압 중이었으면) 0.5 mm 후퇴·N₂ 냉각 ON·카메라 후퇴. `POSITION`, `FORCE_CTRL` 에서 `t_set_c` 가 있으면 온도 루프도 동작한다 (`None` 이면 히터 OFF).

### 7.2 실행 주기
| 루프 | 주기 | 내용 | 근거 |
|---|---|---|---|
| 기본 틱 | 1 ms | 플랜트 계산, 센서 샘플링 | — |
| 하중 루프 | 1 ms | I-P 제어 → Z 서보 속도 명령 | 설계 24쪽 |
| 온도 루프 | 10 ms | 모델 피드포워드 + PID → 히터 duty | 설계 24쪽 |
| 시퀀서 | 10 ms | 단계 전환, 인터록 검사 | — |
| HMI 갱신 | 50 ms | `ProcessState` 전달 | — |

호출 방식 (펌웨어와 플랜트를 같은 함수 모양으로 맞춘다):
```python
sensors   = plant.step(dt_s=0.001, act=actuators)   # 플랜트 1 틱
actuators = firmware.tick(sensors, setpoint)        # 펌웨어 1 틱
```

### 7.3 센서 입력 / 구동 출력
| 구분 | 신호 | 형식 · 범위 | 모델링 | 근거 |
|---|---|---|---|---|
| 센서 | `loadcell_n` | float, 0–100 N | 24-bit, 4 kSPS, 잡음 σ 0.03 N | 로드셀 100 N FS · 잡음은 중간 24쪽 하중 루프 모델 값 |
| 센서 | `tc_tool_c`, `tc_tool2_c` | float | 1차 지연 0.3 s, 2중화 (`tc_tool2_c`는 HW 한계 제어기 TC2와 같은 열전대) | 열전대 ×3 |
| 센서 | `tc_chuck_c` | float | 1차 지연 0.3 s | |
| 센서 | `z_enc_mm` | float, 0–65 mm (상한 0, 하강 +) | 유효 분해능 0.1 µm | Z 스트로크 65 mm · 볼스크루 Ø12 C5 + 서보 엔코더 (리드 오차 · 백래시 고려) |
| 센서 | `p_chamber_torr` | float | P(t) = P_ult + (760 − P_ult)·e^(−t/τ), τ = 9.4 s, P_ult = 5×10⁻⁴ Torr → 10⁻³ Torr 약 133 s | 챔버 300×300×117 + 벨로즈 · 배관 11.3 L · `[가정]` 2단 로터리 5 m³/h, 유효 1.2 L/s, 탈기체 무시 |
| 센서 | `coolant_lpm` | float | 정격 2.0 L/min | 수랭 재킷 제거 열 198 W (중간 CAD_04) |
| 센서 | `door1_closed`, `door2_closed`, `estop_ok`, `cam_inserted`, `h2_leak_ok` | bool | — | 도어 2개(로드락 문 · 챔버 뚜껑)를 따로 읽는다 |
| 센서 | `sr_stop_ok`, `sr_heat_ok` | bool | 안전 릴레이 기능 그룹 상태 (읽기 전용) | HW 8.3 |
| 센서 | `k_feedback_ok`, `sto_state` | bool | K1 · K2 용착 감시, 서보 STO 상태 (읽기 전용) | HW 8.3 |
| 센서 | `cmd_seq_echo` | int | 플랜트가 마지막으로 받은 명령의 `seq` — 펌웨어가 왕복 지연을 잰다 | 7.4 (v0.4 추가) |
| 구동 | `seq` | int | 펌웨어 틱 번호 (명령마다 1씩 증가) | 7.4 (v0.4 추가) |
| 구동 | `heater_duty` | 0–1 (최대 1 kW) | 48 V DC PWM | AlN 히터 |
| 구동 | `chuck_heater_duty` | 0–1 | SSR | 시스 히터 |
| 구동 | `z_vel_cmd_mm_s` | float | 서보 1차 지연 5 ms + 통신 지연 | 200 W 서보 |
| 구동 | `gas_valve`, `pump_on`, `coolant_n2_on` | enum / bool | — | |
| 구동 | `camera_in` | bool | 진입 · 후퇴 0.5 s `[가정]` | v0.6 |
| 구동 | `sw_stop_request` | bool | SW 정지 요청 — SR1 입력에 직렬인 릴레이를 연다 → 실제 STO는 안전 릴레이가 건다 | 8.3 (v0.1 `sto_active` 대체) |

### 7.4 SIL 실행 구성 (v0.4 추가 · 작업 13–15)
```python
s_fw = bus.sensors(plant_sensors | hw_status)        # 센서 지연 (전체 지연의 40 %)
act  = firmware.tick(s_fw, setpoint)                  # software/firmware_sil, 1 ms
act  = bus.command(act)                               # 명령 지연 (나머지 60 %)
act, hw_status = hw.tick(plant_sensors, act, reset)   # HW 인터록: 지연 없음, 참값 사용 (하드와이어)
plant_sensors = plant.step(dt_s=0.001, act=act)       # simulation/digital_twin/plant.py
```
| 항목 | 값 | 근거 |
|---|---|---|
| 루프 주기 | 하중 · 위치 1 ms, 툴 · 척 온도 10 ms | 7.2 · 테스트 `test_loop_periods_1ms_force_10ms_temp` |
| 센서 잡음 · 분해능 | 로드셀 σ 0.03 N, Z 0.1 µm, 열전대 1차 지연 0.3 s | 7.3 · `hardware/specs/hw_params.json` |
| 통신 지연 | 기본 5 ms (센서+명령 합계), 시험 2–14 ms | 중간 24쪽 지연 여유 |
| 접촉 인계 | 시퀀서가 POSITION 으로 20 µm/s 탐색 → 0.3 N 감지 → `FORCE_CTRL` (펌웨어 `contact_n` 0.3 N, 진입 시 0.15 N 이상이면 즉시 I-P 인계) | v0.6 수정: 1 N 이면 5 N 가접합이 6.5 N 까지 튐 → 5.01 N |
| 지연 감시 | 왕복(`seq` − `cmd_seq_echo`) > 8 ms → A901 경고, > 11 ms → 하중 제어 정지 · 0.5 mm 후퇴 · A902 | SIL 스윕: 12 ms에서 오버슈트 3.7 N, 14 ms에서 발산 |
| 히터 감시 | 히터 명령 0인데 툴이 0.5 s 동안 +30 K 넘게 오름 → `sw_stop_request` (SR1) · A010 | SIL 폭주 시험: 히터 블록 최고 718 → 320 °C |

### 7.5 코드 위치 · 시퀀서용 장비 (v0.6)
| 모듈 | 파일 | 담당 |
|---|---|---|
| 신호 정의 | `software/firmware_sil/signals.py` — `Setpoint` · `Sensors` · `Actuators` · `FirmwareStatus` · `MachineBackend` | 공용 |
| SIL 펌웨어 | `software/firmware_sil/firmware.py` (dict 입출력) | 고민수 |
| 시퀀서용 장비 | `software/firmware_sil/backend.py` — `SilBackend(seed, delay_s)`: 7.4 순서로 1 ms 틱, 시퀀서와의 경계에서만 dataclass 로 변환 | 최인수 |
| HW 인터록 | `hardware/wiring/sim/hw_interlock.py` · 값 `hardware/specs/hw_params.json` | 고민수 |
| 플랜트 | `simulation/digital_twin/plant.py` (고민수 SIL4 + 카메라 기구 · 가스 벤트) | 공동 |
| SIL 시나리오 | `simulation/sil/` (시간표 시험 · 교차 확인 · 시퀀서 연결 교차 확인 `sequencer_check.py`) | 공동 |

`MachineBackend`: `step(dt_s, setpoint) → (Sensors, FirmwareStatus)`, `inject_fault(name)`, `clear_faults()`, `reset_safety()`.
`FirmwareStatus` 주요 필드: `hw_heater_cut` · `sto_active` · `gas_power` (안전 릴레이 출력), `hw_trips` (지금 열린 HW 입력 — 원인이 남았는지), `hw_latched` (래치), `fw_trips` · `fw_alarms` (펌웨어 감시), `rtt_ms`.
시퀀서가 받는 센서는 펌웨어와 같은 통신 지연을 거친 값이다.

---

## 8. 인터록 신호 목록

HW = 하드와이어 회로 (고민수 회로도) · SW = 펌웨어 감시(1 ms, 고민수) + 시퀀서 판정(10 ms, 최인수).
HW 인터록은 SW와 별개로 동작해야 하며, SW는 같은 신호를 읽어 알람과 로그만 남긴다.

| ID | 이름 | 구분 | 작동 조건 | 동작 | 복구 조건 | 알람 |
|---|---|---|---|---|---|---|
| `IL_ESTOP` | 비상정지 | HW (SR1) | 비상정지 버튼 눌림 (2채널) | 히터 전원 차단, STO, 가스 밸브 닫힘 | 버튼 해제 + `RESET` | A001 |
| `IL_DOOR` | 도어 열림 | HW (SR1) | 동작 중 도어 1 · 2 중 하나라도 열림 | 히터 차단, Z 정지(STO + 브레이크), 가스 밸브 닫힘 | 도어 닫힘 + `RESET` | A002 |
| `IL_OVERTEMP` | 과열 | HW (SR2) + SW | HW: TC2 한계 제어기 430 °C + 바이메탈 서모스탯 430 °C · SW: 열전대 410 °C 초과 또는 2중 열전대 차이 > 15 °C | 히터 차단, 냉각 ON (Z는 유지) | 툴 < 100 °C + `RESET` | A003 |
| `IL_COOLANT` | 냉각수 유량 부족 | HW (SR2) | 유량 < 1.0 L/min (정격 2.0) | 히터 차단 (Z는 유지) | 유량 회복 + `RESET` | A004 |
| `IL_OVERLOAD` | 과하중 | SW + HW (SR1) | SW: 하중 > 55 N (KPI 50 N + 여유) · HW: 하중 > 90 N (로드셀 앰프 비교기, 100 N FS 보호) | SW: Z 정지 후 0.5 mm 후퇴 · HW: 히터 차단 + STO (후퇴 불가 — SW가 못 막았을 때의 마지막 단) | 하중 < 1 N + `RESET` | A005 |
| `IL_H2_LEAK` | 가스 누설 | HW (SR2) | H₂ 감지기 작동 | 가스 밸브 차단(Q3), 히터 차단 | 감지 해제 + `RESET` | A006 |
| `IL_QTIME` | Q-time 초과 | SW | 환원 후 `qtime_limit_min` 초과 | 본딩 진입 금지, 재환원 요청 | 재환원 완료 | A007 |
| `IL_CAM_HEAD` | 카메라 진입 중 헤드 하강 | SW | `cam_inserted` = true 이고 `z_mm` > 15 mm (상한 기준 하강량) | Z 하강 명령 무시, Z 정지 | 카메라 후퇴 | A008 |
| `IL_HEATER_WATCH` | 히터 이상 가열 (v0.4 추가) | SW → HW (SR1) | 히터 명령 0인데 툴 +30 K / 0.5 s | `sw_stop_request` → SR1 (히터 · STO · 가스 차단) | 원인 제거 + `RESET` | A010 |
| `IL_TOOL_HOT` | 고온 툴 교체 잠금 | SW | 툴 ≥ 60 °C에서 교체 요청 | HMI 교체 버튼 잠금 | 툴 < 60 °C | A009 |
| `IL_DELAY` | 통신 지연 (v0.6 표시용 ID) | SW (펌웨어) | 명령 왕복 > 8 ms 경고 · > 11 ms 정지 | 하중 제어 정지 · 0.5 mm 후퇴 | 지연 회복 + `RESET` | A901 / A902 |

### 8.0 HW 안전 회로 구성 (v0.2 추가 · 회로도 `hardware/wiring/WIR_02`)
| 그룹 | 입력 (모두 2채널 NC 직렬) | 동작 | 응답 |
|---|---|---|---|
| SR1 정지군 | `IL_ESTOP` · `IL_DOOR` · `IL_OVERLOAD`(90 N) · SW 정지 요청 | K1 · K2 개방(히터) + STO(Z 토크, SBC 브레이크) + Q3 차단(가스 밸브) | STO ≤ 26 ms · 히터 ≤ 37 ms |
| SR2 가열 차단군 | `IL_OVERTEMP`(430 °C) · `IL_COOLANT`(1 L/min) · `IL_H2_LEAK` | K1 · K2 개방(히터). `IL_H2_LEAK`는 Q3도 차단. Z 서보는 살아 있어 SW가 후퇴 · 냉각을 계속 | 히터 ≤ 37 ms (430 °C 판정 0.1 s 별도) |

- SR1 · SR2는 설정형 안전 릴레이 한 대의 두 기능 그룹이다 (제어반 BOM 31). K1 · K2 코일은 두 그룹 출력을 직렬로 거친다.
- 리셋: 수동 리셋 버튼(하강 에지)만으로 복구, 자동 재기동 없음. 원인이 남아 있거나, 한 채널만 열렸던 기록(채널 불일치)이 있거나, K1 · K2 용착이 감지되면 리셋을 거부한다.
- SW는 `sr_stop_ok` · `sr_heat_ok` · `k_feedback_ok` · `sto_state` 를 읽어 알람 · 로그만 남기고, 차단에는 관여하지 않는다. SW가 정지를 원할 때는 `sw_stop_request`로 SR1을 연다.
- SIL에서는 `hardware/wiring/sim/hw_interlock.py`의 `HwInterlock.tick(sensors, act, reset)`을 펌웨어 출력과 플랜트 사이에 넣는다 (7.2 호출 방식과 같은 모양, 1 ms 틱). 고장 주입 시험 17건은 `test_hw_interlock.py`, 펌웨어와 함께 돌린 SIL 교차 확인 9건은 `software/tests/test_firmware_sil.py`, 시퀀서까지 연결한 교차 확인 11건(복구 포함)은 `software/tests/test_sil_integration.py` · `docs/sil_crosscheck.md` 4.2.

### 8.1 알람 수준
| 수준 | 의미 | 동작 |
|---|---|---|
| `INFO` | 기록만 | 로그 |
| `WARN` | 공정은 계속, 주의 | HMI 노란색 표시 |
| `FAULT` | 공정 중단 | `FAULT` 단계로, 확인 + 리셋 필요 |
| `ESTOP` | 즉시 정지 | HW 차단 + `FAULT` |

### 8.2 알람 코드 범위
| 범위 | 분류 |
|---|---|
| A001–A099 | 인터록 |
| A101–A199 | 레시피·명령 오류 |
| A201–A299 | 환원 |
| A301–A399 | 정렬·가접합 |
| A401–A499 | 배기 |
| A501–A599 | 냉각 |
| A901–A999 | 내부 오류 · 통신 |

### 8.3 알람 코드 목록 (v0.6)
전체 목록과 수준은 `software/control/alarms.py` 의 `ALARMS`.
| 코드 | 수준 | 내용 | 비고 |
|---|---|---|---|
| A001–A006 | ESTOP / FAULT | HW 인터록 (비상정지 · 도어 · 과열 · 냉각수 · 과하중 · H₂) | 원인이 남아 있으면 RESET 거부 |
| A007 | WARN | Q-time 초과 → 재환원 | |
| A008 | FAULT | 카메라 진입 중 헤드 하강 | |
| A009 | WARN | 툴 고온 교체 잠금 | |
| A010 | FAULT | 히터 감시 (명령 0 인데 온도 상승) → SW 정지 요청 | v0.4 고민수 |
| A101 · A102 | WARN | 레시피 범위 오류 · 허용되지 않는 명령 | 사건성 |
| A201 · A202 | FAULT | 환원 · 본딩 승온 시간 초과 | 사건성 |
| A301 · A302 · A303 | FAULT | 정렬 3회 실패 · 가접합 하중 · 접촉 감지 실패 | 사건성 |
| A401 · A501 | FAULT | 배기(300 s) · 냉각 시간 초과 | 사건성 |
| A901 | WARN | 통신 지연 > 8 ms | v0.4 고민수 |
| A902 | FAULT | 통신 지연 > 11 ms → 가압 거부 | v0.4 고민수 |
| A903 | FAULT | Q-time 재초과 | 사건성 |
| A904 | FAULT | 제어 주기 초과 | v0.6: 최인수 A901 에서 번호 이동 |
| A905 | FAULT | 시퀀서 내부 예외 | v0.6: 최인수 A902 에서 번호 이동 |

사건성 알람은 원인 해소라는 개념이 없어 확인(ACK)만 하면 RESET 을 막지 않는다 (v0.6 수정: 이전에는 영구히 RESET 거부).

---

## 9. 공정 로그 (CSV)
- 파일: `logs/YYYYMMDD_HHMMSS_<recipe>.csv`, 100 ms 간격 + 이벤트 발생 시 즉시 1줄
- 열: `t_s, step, t_tool_c, t_chuck_c, t_set_c, force_n, force_set_n, z_mm, p_chamber_torr, gas_mode, qtime_elapsed_s, heater_duty, event, alarm_code`
- 공정 종료 시 요약 1줄: 레시피 전체, 최종 정렬 오차, 수율 예측값

## 10. 비전·수율 모듈 호출
| 모듈 | 함수 | 입력 | 출력 |
|---|---|---|---|
| `software/vision` | `align(images_top, images_bottom, calib, template)` | 상부·하부 각각 [L, R] 마크 영상 (또는 (ROI 영상, ROI 원점) 튜플), 시야별 아핀 행렬 `{top, bottom}`, 템플릿 | `{dx_um, dy_um, dtheta_deg, ok, scores}` |
| `software/yield_sim` | `predict(recipe, n_wafers=200)` | 레시피 (온도, 시간, Rq, f111, ΔT) | `{yield, yield_ci95, area_ratio_mean, interface_temp_c, die_xy_mm, area_ratio_map, pass_map, map_yield, inputs}` |

---

## 11. 고민수 확인 요청 목록 (v0.2 답변)
- [x] 8장 인터록: 회로도 WIR_02의 신호 이름을 `IL_` 이름으로 바꿔 맞춤. HW 6종을 SR1 정지군 / SR2 가열 차단군으로 나눠 규약의 동작 차이(Z 유지 여부, 가스 차단)를 회로로 구현 (8.0). v0.1 회로의 '압력' 입력은 빼고 `IL_H2_LEAK`(H₂ 감지기)로 바꿈 — 배기 압력 이상은 SW 알람(A401)으로 충분
- [x] `IL_OVERLOAD`: SW 55 N 유지 + HW 90 N 추가 (2단). `IL_COOLANT`: 1.0 L/min (정격 2.0 L/min, 중간 CAD_06 S8 값과 같음). 카메라 안전 높이: 하강량 15 mm (IF_02 스윕에서 17.5 mm일 때 다이–카메라 틈 5 mm → 2.5 mm 여유)
- [x] 7.3 센서: 로드셀 잡음 σ 0.03 N, Z 유효 분해능 0.1 µm, 배기 곡선 τ 9.4 s · 10⁻³ Torr 약 133 s (시간 초과 300 s)
- [x] 6장: 퍼지 30 s `[가정]`. 환원 120 s는 HW로 확정할 수 없어 `[가정]` 유지
- [x] 빠진 HW 신호: `door1_closed` · `door2_closed`(도어 2개), `sr_stop_ok` · `sr_heat_ok` · `k_feedback_ok` · `sto_state`(읽기 전용), `sw_stop_request`(v0.1 `sto_active` 대체 — STO는 HW만 건다)
- [x] (v0.4) `IL_OVERLOAD` HW 트립(90 N)도 A005로 둔다. HW 단 작동 여부는 `sr_stop_ok`와 로그로 구분. A010은 히터 감시(`IL_HEATER_WATCH`)에 쓴다

### 11.1 최인수 확인 요청 (v0.4) — v0.6 답변
- [x] 7.4 지연 감시 임계값 8 ms / 11 ms와 A901 · A902 수준(WARN / FAULT): 그대로 채택. 최인수 쪽 기존 A901(주기 초과) · A902(내부 예외)는 A904 · A905 로 옮김
- [x] `IL_HEATER_WATCH`(A010) 추가와 임계값 30 K / 0.5 s: 채택. 시퀀서 · HMI 에 표시 추가
- [x] `seq` · `cmd_seq_echo` 신호 추가: 채택 (`Sensors.cmd_seq_echo`, `FirmwareStatus.rtt_ms`)
- [x] `IL_QTIME` · `IL_TOOL_HOT`: 시퀀서 연결 교차 확인에 추가 → 11/11 일치 (`docs/sil_crosscheck.md` 4.2)

### 11.2 v0.6 통합 때 고친 것 (고민수 확인 요청)
- [ ] 펌웨어 `contact_n` 1.0 → 0.3 N, `FORCE_CTRL` 진입 시 즉시 인계 (가접합 오버슈트 6.5 → 5.01 N)
- [ ] 펌웨어 출력에 `camera_in` 추가, 플랜트에 카메라 기구 · 가스 벤트 추가 (시퀀서 정렬 · 재환원용)
- [ ] `SilBackend.reset_safety()`: 펌웨어 래치 해제 후 통신 지연만큼 기다렸다가 릴레이 리셋 (A010 뒤 SR1 이 안 붙던 문제)
- [ ] `hardware/specs/hw_params.json` 이 main 에 없어 규약 v0.4 값으로 복원함 → 원본으로 교체 부탁 (SIL 결과는 원본 수치와 같게 나옴)
- [ ] 퍼지 30 s `[가정]` 채택 (레시피 기본값 10 → 30 s)

## 변경 이력
| 버전 | 날짜 | 작성 | 내용 |
|---|---|---|---|
| v0.1 | 2026-11-29 | 최인수 | 초안 |
| v0.2 | 2026-11-30 | 최인수 | 수율 모듈 폴더명 `yield_sim`으로 변경 (`yield`는 파이썬 예약어), `predict` 반환 필드 확정, 하중은 수율 입력에서 제외 (Liu 모델은 0.69 MPa 고정 가정) |
| v0.2-HW | 2026-11-29 | 고민수 | HW 확인 답변 (별도 분기에서 작성): 인터록 HW 그룹(8.0) · 임계값 · 센서 사양 · 빠진 신호 · 퍼지/배기 시간 |
| v0.3 | 2026-12-01 | 최인수 | 비전 `align` 입력을 마크 2개(L, R)와 ROI 원점 포함 형식으로 확정, 플랜트 모델은 `simulation/digital_twin` 패키지로 구현 |
| v0.4 | 2026-12-01 | 최인수 | 시퀀서 구현 반영: 신호 정의 코드화, 모드별 펌웨어 동작, 가접합 접촉 탐색, Q-time 재환원 규칙, 명령 허용 단계 (main 병합, PR #7) |
| v0.4-SIL (제안) | 2026-12-01 | 고민수 | v0.3에 v0.2-HW 답변 합침 · SIL 실행 구성(7.4) · `seq`/`cmd_seq_echo` · `IL_HEATER_WATCH`(A010) · A901/A902 · 11.1 확인 요청 |
| v0.5 | 2026-12-01 | 최인수 | HMI 구현 반영: 정상상태 빨리감기(3.3), `ProcessState` 표시용 필드 |
| v0.6 | 2026-12-01 | 최인수 | **통합**: v0.4-SIL(HW·SIL) + v0.4·v0.5(시퀀서·HMI). 7.5 코드 위치 · `SilBackend`, 8.3 알람 목록(A904 · A905 이동, 사건성 알람), `CLEAR_FAULTS`, 11.1 답변 · 11.2 수정 사항 |
