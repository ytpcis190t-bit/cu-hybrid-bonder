# SIL 펌웨어 작업 안내 (담당: 고민수)

> **상태 (2026-12-01): 완료 · 통합됨.** 고민수 SIL4(펌웨어 · 플랜트 · 통신 지연 · 교차 확인 9/9)를 최인수가 시퀀서 · HMI 와 통합했다 (규약 v0.6).
> 결과와 통합 때 고친 것은 `docs/sil_crosscheck.md` (4.2 · 8장). 아래는 처음 작업을 나눌 때의 안내로 남겨 둔다.

작업 순서표 13·14·15번. 실물 제어기 대신, 고정 주기로 도는 펌웨어 코드가 디지털 트윈 플랜트를 제어하는 SIL(Software-in-the-Loop) 구조를 만든다.

## 1. 전체 구조에서 내 위치

```
HMI ─▶ 공정 시퀀서 (최인수, software/control/sequencer.py)
            │ Setpoint (10 ms)              ▲ Sensors, FirmwareStatus
            ▼                               │
        ┌───────────── SilBackend (고민수) ─────────────┐
        │  SilFirmware.tick(Sensors, Setpoint) → Actuators  (1 ms)  │
        │  Plant.step(dt, Actuators) → Sensors           (1 ms)  │
        └──────────────────────────────────────────────┘
```

시퀀서는 장비가 `MachineBackend` 모양이기만 하면 된다. 지금은 임시 대역 `StubBackend` 를 쓰고 있고, 완성되면 `SilBackend` 로 바꿔 끼운다.

## 2. 이미 있는 것 (그대로 가져다 쓰기)

| 파일 | 내용 |
|---|---|
| `software/firmware_sil/signals.py` | 신호 정의 `Setpoint`, `Sensors`, `Actuators`, `FirmwareStatus`, `MachineBackend` — **함부로 바꾸지 말 것** (바꿀 때는 규약 버전 올리고 PR) |
| `software/control/loops.py` | `ForceLoop` (1 ms I-P), `TemperatureLoop` (10 ms FF+PID) |
| `software/control/controllers.py` | `PID`, `IPController` (척 온도 루프에 PID 사용 가능) |
| `simulation/digital_twin/plant.py` | 플랜트 전체: 열·Z축·로드셀·챔버·카메라·안전 릴레이·고장 주입 |
| `software/control/stub_backend.py` | **참고용 최소 구현**. 이걸 출발점으로 정식 펌웨어를 만들면 된다 |
| `docs/interface_spec.md` | 7장 (신호·주기·모드별 동작), 8장 (인터록) |

## 3. 만들 것

### 13번: `software/firmware_sil/firmware.py` — `SilFirmware`
- `tick(sensors, setpoint) -> Actuators` 를 1 ms 마다 호출
- **고정 주기 스케줄러**: 하중 루프 1 ms, 온도·척 루프 10 ms (틱 카운터로 나눔)
- **모드 처리** (규약 7.1): `IDLE`, `TEMP_ONLY`, `POSITION`, `FORCE_CTRL`, `SAFE`
  - 모드가 바뀔 때 범프리스 초기화 (예: `FORCE_CTRL` 진입 시 `ForceLoop.reset(현재 하중)`)
  - `SAFE`: 히터 OFF, 진입 위치에서 0.5 mm 후퇴, N₂ 냉각 ON, 카메라 후퇴
- **HW 인터록 반응**: `sensors.safety_relay_ok` 가 False 면 `sto_active=True`, 히터 duty 0
- **주기 초과 감지**: 한 틱 계산 시간이 예산(예: 1 ms 의 50 %)을 넘으면 `loop_overrun=True` → 시퀀서가 `A901`
- `status() -> FirmwareStatus`

### 14번: `software/firmware_sil/backend.py` — `SilBackend` (통합 때 최인수 작성)
- `MachineBackend` 4개 메서드 구현: `step`, `inject_fault`, `clear_faults`, `reset_safety`
- 안에서 `SilFirmware` 와 `Plant` 를 1 ms 씩 번갈아 호출
- 선택: 시퀀서 → 펌웨어 통신 지연(EtherCAT) 모델 추가

### 15번: 인터록 교차 확인
- 회로도의 신호 이름이 규약 8장 / `software/control/interlocks.py` 의 `IL_...` 이름과 같은지
- 임계값(과하중 55 N, 냉각수 0.5 L/min, 카메라 안전 높이 40 mm, 열전대 불일치 15 °C) 확정 → `InterlockConfig` 기본값 수정 PR
- 회로도의 안전 릴레이 입력과 `Plant._relay_inputs()` 가 같은지

## 4. 완료 기준 (테스트)

`software/tests/test_sil_backend.py` 가 준비돼 있다. `SilBackend` 를 만들기 전에는 자동으로 건너뛰고(skip), 만들면 실행된다.

```bash
python -m pytest software/tests/test_sil_backend.py -v
```

통과해야 할 것:
1. 고정 설정값만으로 온도 250 °C, 하중 44 N 을 유지 (시퀀서 없이)
2. 시퀀서와 연결해 전체 공정이 `DONE` 까지 진행
3. 고장 주입 시 HW 인터록(도어·비상정지·냉각수·H₂)은 릴레이 차단 + STO, SW 인터록(과하중·카메라)은 SAFE 후퇴

## 5. 작업 방법
- 브랜치: `feature/sil-firmware` (필요하면 `feature/sil-backend` 로 나눔)
- `signals.py` 를 바꿔야 하면 먼저 최인수와 상의 → 규약 버전 올리기
- PR 리뷰어: `ytpcis190t-bit`
