# 인터페이스 규약 (Interface Specification)

| 항목 | 내용 |
|---|---|
| 문서 버전 | v0.5 |
| 작성 | 최인수 (SW) |
| 검토 | 고민수 (HW·SIL 펌웨어): 7장 펌웨어 신호, 8장 인터록 신호 |
| 근거 | 중간고사 설계 발표 (본딩 조건 9·14쪽, 히터 18쪽, 비전 21–22쪽, 제어 23–24쪽, 안전 26쪽) |

> `[확인]` 표시는 고민수가 하드웨어 사양을 기준으로 값을 확정해야 하는 항목입니다.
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
- 1 ms 계산이 배속을 따라가지 못하면(약 25× 이상), **정상상태 유지 구간**(환원 유지·본딩 유지 중 온도 ±2 °C, 하중 ±1 N 이내)만 빨리감기한다. 단계가 끝나기 2 s 전부터는 다시 1 ms 로 계산하고, 빨리감기한 시간은 공정 로그에 이벤트로 남긴다.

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
| `reduce_time_s` | 환원 유지 시간 | 120 | 30–600 | `[확인]` 팀 가정 |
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
| `ACK_ALARM(code)` | `FAULT` | 알람 확인 |
| `RESET` | `FAULT` | 모든 인터록·HW 입력이 정상이고 FAULT 알람이 확인됐을 때만 `IDLE`로, 장비 안전 릴레이 재투입 |
| `SET_SIM_SPEED(x)` | 전체 | 1, 10, 60 중 하나 |
| `INJECT_FAULT(name)` | 전체 (데모 모드) | 데모용 고장 주입: `door_open`, `overtemp`(히터 SSR 단락), `overload`, `coolant_low`, `qtime_delay`, `cam_in`, `estop`, `h2_leak` |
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
| `LOADLOCK_PURGE` | 로드락 N₂ 퍼지, 시편 투입 | `START` | 퍼지 시간 경과 `[확인]` | — |
| `REDUCTION` | 챔버 N₂/H₂ 4 %, 상압에서 `reduce_temp_c`까지 가열·유지 | 퍼지 완료 | 유지 시간 경과 → Q-time 타이머 시작 | `A201` |
| `ALIGN` | 비전 NCC 검출 + 아핀 보정, XYθ 보정 | 환원 완료 | 오차 ≤ ±1 µm | 3회 실패 시 `A301` |
| `TACK` | 상압에서 `tack_force_n`으로 가접합: 빠른 접근(접촉 높이 −0.1 mm) → 20 µm/s 접촉 탐색(0.3 N 감지) → 하중 램프 | 정렬 OK | 하중 도달 후 2 s 유지 | 탐색 `A303`, 하중 `A302` |
| `PUMPDOWN` | 가스 차단, 10⁻³ Torr까지 배기 | 가접합 완료 | `p_chamber_torr` ≤ 1×10⁻³ | `A401` |
| `BOND` | `bond_temp_c`까지 승온, `bond_force_n` 가압(램프 0.5 s), 유지 | 배기 완료 | 목표 온도 도달 후 `bond_time_min` 경과 | 승온 `A202` |
| `COOL` | 히터 OFF, N₂ 냉각 채널 ON, 하중 해제 | 본딩 완료 / `STOP` | `t_tool_c` ≤ `cool_target_c` | `A501` |
| `UNLOAD` | Z 상한 후퇴, 수율 예측 실행 | 냉각 완료 | 완료 | — |
| `DONE` | 결과 표시 | 언로드 완료 | 다음 `START` | — |
| `FAULT` | 펌웨어 `SAFE` 모드 (히터 OFF, Z 0.5 mm 후퇴, N₂ 냉각 ON). HW 인터록이면 릴레이가 히터 전원 차단 + STO 로 Z 정지 | 인터록 작동 / `ESTOP` / 시간 초과 | `ACK_ALARM` + `RESET` | — |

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
| `camera_in` | 2시야 카메라 진입 명령 |

모드별 펌웨어 동작: `IDLE` 히터 OFF·Z 정지 / `TEMP_ONLY` 온도 루프·Z 정지 / `POSITION` Z 위치 제어 / `FORCE_CTRL` 하중 루프 (진입 시 현재 하중으로 범프리스 초기화) / `SAFE` 히터 OFF·진입 위치에서 0.5 mm 후퇴·N₂ 냉각 ON·카메라 후퇴. `POSITION`, `FORCE_CTRL` 에서 `t_set_c` 가 있으면 온도 루프도 동작한다.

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
| 센서 | `loadcell_n` | float, 0–100 N | 24-bit, 4 kSPS, 잡음 σ `[확인]` | 로드셀 100 N FS |
| 센서 | `tc_tool_c`, `tc_tool2_c` | float | 1차 지연 0.3 s, 2중화 | 열전대 ×3 |
| 센서 | `tc_chuck_c` | float | 1차 지연 0.3 s | |
| 센서 | `z_enc_mm` | float, 0–65 mm | 분해능 `[확인]` | Z 스트로크 65 mm |
| 센서 | `p_chamber_torr` | float | 배기 곡선 `[확인]` | 10⁻³ Torr |
| 센서 | `coolant_lpm` | float | — | 수랭 재킷 |
| 센서 | `door_closed`, `estop_ok`, `cam_inserted`, `h2_leak_ok` | bool | — | |
| 센서 | `thermostat_ok`, `safety_relay_ok` | bool | 서모스탯 430 °C · 안전 릴레이 (래치) | 설계 23쪽 |
| 구동 | `heater_duty` | 0–1 (최대 1 kW) | 48 V DC PWM | AlN 히터 |
| 구동 | `chuck_heater_duty` | 0–1 | SSR | 시스 히터 |
| 구동 | `z_vel_cmd_mm_s` | float | 서보 1차 지연 5 ms + 통신 지연 | 200 W 서보 |
| 구동 | `gas_valve`, `pump_on`, `coolant_n2_on` | enum / bool | — | |
| 구동 | `sto_active` | bool | Z축 토크 차단 | STO 입력 |
| 구동 | `camera_in` | bool | 진입·후퇴 0.5 s | |

### 7.4 코드 위치와 장비 인터페이스
- 신호 정의: `software/firmware_sil/signals.py` (`Setpoint`, `Sensors`, `Actuators`, `FirmwareStatus`, `MachineBackend`) — 시퀀서와 펌웨어가 함께 import
- 플랜트: `simulation/digital_twin/plant.py` 의 `Plant.step(dt_s, act) → Sensors`
- 시퀀서가 기대하는 장비 모양 (`MachineBackend`): `step(dt_s, setpoint) → (Sensors, FirmwareStatus)`, `inject_fault(name)`, `clear_faults()`, `reset_safety()`
- 임시 대역: `software/control/stub_backend.py` (SIL 펌웨어 완성 전까지). SIL 펌웨어는 같은 모양의 `SilBackend` 로 교체

---

## 8. 인터록 신호 목록

HW = 하드와이어 회로 (고민수 회로도) · SW = 시퀀서 로직 (최인수 코드).
HW 인터록은 SW와 별개로 동작해야 하며, SW는 같은 신호를 읽어 알람과 로그만 남긴다.

| ID | 이름 | 구분 | 작동 조건 | 동작 | 복구 조건 | 알람 |
|---|---|---|---|---|---|---|
| `IL_ESTOP` | 비상정지 | HW | 비상정지 버튼 눌림 | 히터 전원 차단, STO | 버튼 해제 + `RESET` | A001 |
| `IL_DOOR` | 도어 열림 | HW | 동작 중 도어 열림 | 히터 차단, Z 정지 | 도어 닫힘 + `RESET` | A002 |
| `IL_OVERTEMP` | 과열 | HW + SW | HW: 서모스탯 430 °C · SW: 열전대 410 °C 초과 또는 2중 열전대 차이 > 15 °C `[확인]` | 히터 차단, 냉각 ON | 툴 < 100 °C + `RESET` | A003 |
| `IL_COOLANT` | 냉각수 유량 부족 | HW | 유량 < 0.5 L/min `[확인]` | 히터 차단 | 유량 회복 + `RESET` | A004 |
| `IL_OVERLOAD` | 과하중 | HW + SW | 하중 > 55 N `[확인]` (KPI 50 N + 여유) | Z 정지 후 0.5 mm 후퇴 | 하중 < 1 N + `RESET` | A005 |
| `IL_H2_LEAK` | 가스 누설 | HW | H₂ 감지기 작동 | 가스 밸브 차단, 히터 차단 | 감지 해제 + `RESET` | A006 |
| `IL_QTIME` | Q-time 초과 | SW | 환원 후 `qtime_limit_min` 초과 | 본딩 진입 금지, 재환원 요청 | 재환원 완료 | A007 |
| `IL_CAM_HEAD` | 카메라 진입 중 헤드 하강 | SW | `cam_inserted` = true 이고 Z < 안전 높이 `[확인]` | Z 하강 명령 무시, Z 정지 | 카메라 후퇴 | A008 |
| `IL_TOOL_HOT` | 고온 툴 교체 잠금 | SW | 툴 ≥ 60 °C에서 교체 요청 | HMI 교체 버튼 잠금 | 툴 < 60 °C | A009 |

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
| A901–A999 | 내부 오류 (예외, 통신 지연 초과) |

### 8.3 알람 코드 목록
전체 목록과 수준은 `software/control/alarms.py` 의 `ALARMS` 에 있다. v0.4 에서 추가: `A102` 허용되지 않는 명령(WARN), `A202` 본딩 승온 시간 초과, `A303` 접촉 감지 실패, `A902` 시퀀서 내부 예외, `A903` Q-time 재초과.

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

## 11. 고민수 확인 요청 목록
- [ ] 8장 인터록: HW/SW 구분, 작동 임계값, 신호 이름이 회로도와 같은지
- [ ] `IL_OVERLOAD` 임계값 55 N, `IL_COOLANT` 0.5 L/min, 카메라 안전 높이
- [ ] 7.3 센서 사양: 로드셀 잡음, Z 엔코더 분해능, 배기 곡선
- [ ] 6장 퍼지·환원 시간
- [ ] 빠진 HW 신호가 있는지

## 변경 이력
| 버전 | 날짜 | 작성 | 내용 |
|---|---|---|---|
| v0.1 | 2026-11-29 | 최인수 | 초안 |
| v0.2 | 2026-11-30 | 최인수 | 수율 모듈 폴더명 `yield_sim`으로 변경 (`yield`는 파이썬 예약어), `predict` 반환 필드 확정, 하중은 수율 입력에서 제외 (Liu 모델은 0.69 MPa 고정 가정) |
| v0.3 | 2026-12-01 | 최인수 | 비전 `align` 입력을 마크 2개(L, R)와 ROI 원점 포함 형식으로 확정, 플랜트 모델은 `simulation/digital_twin` 패키지로 구현 |
| v0.4 | 2026-12-01 | 최인수 | 시퀀서 구현 반영: 신호 정의 코드화(7.4), `camera_in`·`thermostat_ok`·`safety_relay_ok` 추가, 모드별 펌웨어 동작, 가접합 접촉 탐색, Q-time 재환원 규칙, 명령 허용 단계, 알람 코드 추가. SIL 펌웨어 담당 고민수 |
| v0.5 | 2026-12-01 | 최인수 | HMI 구현 반영: 정상상태 빨리감기 규칙(3.3), `ProcessState` 표시용 필드 추가 |
