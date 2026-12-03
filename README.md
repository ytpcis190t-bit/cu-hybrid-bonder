# 교육용 Cu–Cu 하이브리드 TC 본더 — 디지털 트윈 & SIL 제어 시스템

> 첨단패키징기술 기말대체 프로젝트 · 최인수 (제어 코어 · HMI · SIL 통합 · 비전 · 수율) · 고민수 (HW 설계 · CAD · 도면 · 배선 · 안전 회로 · BOM · SIL 펌웨어)

| 바로 가기 | |
|---|---|
| 실행 파일 (Windows, 파이썬 불필요) | [Release v1.0 → `CuHybridBonder_HMI_v1.0_win64.zip`](../../releases/tag/v1.0) |
| 시연 영상 (3분 20초, 자막) | [`demo_v1.0_auto.mp4`](../../releases/download/v1.0/demo_v1.0_auto.mp4) · 대본 [`docs/demo_script.md`](docs/demo_script.md) |
| 고도화 전후 비교 | [`docs/upgrade_comparison.md`](docs/upgrade_comparison.md) |
| 트러블슈팅 17건 | [`docs/troubleshooting.md`](docs/troubleshooting.md) · Issue [`[T01]`–`[T17]`](../../issues?q=is%3Aissue+label%3Atroubleshooting) |
| 검증 | 자동 테스트 132개 · HW 인터록 17/17 · SIL 교차 확인 9/9 · 시퀀서 연결 11/11 |

![HMI 정상 공정 완료](docs/diagrams/hmi_done.png)

## 1. 장비 개요 (기능 / 목적)
<!-- 담당: 고민수 (HW) · README 정리: 최인수 -->

### 1.1 목적 · 핵심 사양
(111) 배향 Cu 의 표면 거칠기 · 산화막을 관리해 **50 N 이하 저하중 · 250 °C 저온**에서 Cu–Cu 하이브리드 접합을 실습하는 교육용 TC 본더입니다.

| 항목 | 사양 | 근거 |
|---|---|---|
| 하중 | 1–50 N (운용 44 N), 로드셀 100 N FS · 24-bit | 중간 KPI |
| 온도 | 툴 최고 400 °C (AlN 펄스 히터 1 kW, 400 °C 까지 6.5 s), 척 히터 별도 | T01 |
| 정렬 | ±1 µm (2시야 카메라 + NCC 서브픽셀, 50 nm 검출) | 3.7 |
| 분위기 | 진공 10⁻³ Torr (배기 약 133 s), N₂ 퍼지 · N₂/H₂ 4 % 환원 (산화막 제거) | `hardware/specs` |
| 외형 | 590 × 540 × 980 mm (풋프린트 ≤ 600 mm KPI) | CAD_09 |
| 웨이퍼 | 150 mm, 정전 척(ESC) Al₂O₃ Ø164 | T04 |

### 1.2 구성 — Rev.B 최종 치수
![Rev.B 조립도](hardware/drawings/CAD_08_RevB_조립도.png)

- **구조**: 화강암 베이스 · 방진 마운트(fn 8 Hz) · 100×100 각관 칼럼(간격 470 mm, 최저 고유진동수 240 Hz, T02)
- **헤드**: Z축 볼스크루 Ø12 C5 + AC 200 W 서보(STO) → 로드셀 → 짐벌 레벨링 → 수냉 재킷 → MACOR 단열(Ti 핀, T05) → AlN 히터 → WC 본딩 툴. 헤드 적층 64 mm · 스트로크 65 mm (CAD_10)
- **챔버**: SUS304 내부 300×300×117 mm, 용접 벨로즈 피드스루, 석영 뷰포트, KF40 게이트 밸브, 가스 MFC
- **스테이지 · 비전**: XY ±10 mm (엔코더 0.05 µm) · θ ±5°, 두께 20 mm 2시야 카메라(슬라이드 삽입, 카메라 진입 중 헤드 하강 금지)
- **제어반 CP-1**: 설정형 안전 릴레이(SR1 · SR2 · 가스 Q3, PL d · Cat.3), TC2 한계 제어기, K1 · K2 접촉기(용착 감시), 48 V 1.2 kW 히터 전원 + MOSFET 드라이버, 서보 드라이브(EtherCAT · STO 2채널), 1 kHz 실시간 제어기 (CAD_11, BOM 18품목)
- 부품 78개 Rev.B 재모델링, 중간 제출 STEP 19개 부품과 형상 일치 확인 (`hardware/cad`)

### 1.3 안전 회로 (하드와이어)
![안전 회로](hardware/wiring/WIR_02_안전회로.png)

| 그룹 | 입력 (2채널 NC 직렬) | 차단 대상 |
|---|---|---|
| **SR1 정지군** | 비상정지 · 도어 2개 · 과하중 90 N · SW 정지 요청 | 히터(K1 · K2 이중) + Z 토크(STO, 브레이크) + 가스 밸브(Q3) |
| **SR2 가열 차단군** | 과열 430 °C(TC2 한계 제어기 + 바이메탈) · 냉각수 < 1.0 L/min · H₂ 누설 | 히터만 (H₂ 는 가스도). Z 는 살려 SW 가 후퇴 · 냉각 |

자동 재기동 금지, 원인이 남은 리셋 거부, 채널 불일치 · K1 용착 감시(리셋 거부, 비상정지 시 K2 가 차단)를 회로 모델로 확인했습니다. 비상정지 응답 STO ≤ 26 ms · 히터 ≤ 37 ms (`hardware/wiring/sim`, 17/17 통과).

### 1.4 HW 설계 검증
| 검사 | 1차안 | 최종안 | 자료 |
|---|---|---|---|
| 5개 자세 정적 간섭 (대기 · 카메라 삽입 · 하강 65 mm · XY ±10 mm) | 2 · 2 · 7 · 8 · 8건 | **0건** | IF_01 |
| 레일 플레이트 ↔ 벨로즈 / 볼스크루 ↔ 벨로즈 | 0 / 7.0 mm | 10.3 / 12.2 mm | IF_02 |
| 피드스루 ↔ 챔버 바닥 (XY 10 mm 이동) | 0 mm | 5.0 mm | `cad/checks` |
| 벨로즈 자유장 | 46 mm (스트로크보다 짧음) | 98 mm → 접합 시 33 mm | CAD_10 |
| 제어반 문 0–105° · 장비 5개 자세 | — | 간섭 0건 (최소 22.6 mm) | CAD_11 |
| 과열 폭주 (MOSFET 단락 1 kW): 바이메탈만 → + TC2 → + SW 감시 | — | 710 → 458 → 304 °C (배선 모델) | SAF_01 |

### 1.5 도면 · BOM · HW 사양값
| 자료 | 내용 |
|---|---|
| [`hardware/drawings`](hardware/drawings) | 중간 CAD_01–07 (Rev.A) · 기말 CAD_08–11 · IF_01–02 (Rev.B), DXF(`dxf/`, `dxf_모델투영_1대1/`) |
| [`hardware/wiring`](hardware/wiring) | WIR_01 전장 블록도 · WIR_02 안전 회로 · 안전 회로 모델 · 고장 주입 17건 |
| [`hardware/bom`](hardware/bom) | 장비 본체 약 4,760만 원 (IR 카메라 제외 약 3,900만 원, 개략 견적 · 부가세 별도) · 제어반 CP-1 18품목 |
| [`hardware/specs/hw_params.json`](hardware/specs) | 플랜트 · 펌웨어 · HW 인터록이 함께 쓰는 사양값 (로드셀 잡음 0.03 N, 열전대 지연 0.3 s, 배기 τ 9.4 s, 냉각수 트립 1.0 L/min, 과하중 55 / 90 N, 과열 410 / 430 °C, 카메라 안전 높이 15 mm …), 항목마다 근거(`basis`) 표기 |
| [`hardware/cad`](hardware/cad) | 형상 · 간섭 · 제어반 · 도면 생성 스크립트 (CadQuery), STEP 4개 (Git LFS) |

## 2. 시스템 아키텍처

실제 장비 대신 **SIL(Software-in-the-Loop) 펌웨어 + HW 안전 회로 모델 + 디지털 트윈 플랜트**가 같은 신호 규약(`docs/interface_spec.md` v0.6)으로 연결됩니다. HMI · 시퀀서 코드는 실제 장비 백엔드로 바꿔도 그대로 쓰도록 `MachineBackend` 인터페이스(`step` · `inject_fault` · `clear_faults` · `reset_safety`) 뒤에 숨겼습니다.

```mermaid
flowchart TB
    HMI["HMI · 50 ms<br/>레시피 · 그래프 · 인터록 · 비전 · 수율 탭<br/>software/hmi"]
    SEQ["공정 시퀀서 · 10 ms<br/>8단계 · 인터록 판정 · 알람 · 로그<br/>software/control"]
    VIS["비전 정렬<br/>software/vision"]
    YLD["수율 예측<br/>software/yield_sim"]
    subgraph BE["SilBackend · 1 ms (software/firmware_sil/backend.py)"]
        BUS["통신 버스<br/>지연 5 ms (2–14 ms 가변)"]
        FW["SIL 펌웨어<br/>하중 1 ms I-P · 온도 10 ms FF+PID<br/>감시: 과열 · 과하중 · 카메라 · 히터 · 지연"]
        HW["HW 인터록<br/>SR1 정지군 · SR2 가열 차단군<br/>hardware/wiring/sim"]
        PL["디지털 트윈 플랜트<br/>열 2-노드 · Z축 · 로드셀 · 챔버 · 카메라<br/>simulation/digital_twin"]
    end
    HMI -- "명령 (START · 고장 주입 · RESET)" --> SEQ
    SEQ -- "상태 · 알람" --> HMI
    SEQ -- "ALIGN" --> VIS
    SEQ -- "공정 종료" --> YLD
    SEQ -- "Setpoint" --> BUS
    BUS -- "Sensors · FirmwareStatus" --> SEQ
    BUS --> FW
    FW -- "Actuators · SW 정지 요청" --> HW
    HW -- "히터 · STO · 가스 전원" --> PL
    PL -- "센서값 (잡음 · 지연 포함)" --> BUS
```

| 계층 | 주기 | 담당 | 핵심 파일 |
|---|---|---|---|
| HMI | 50 ms 화면 · 시뮬레이션은 별도 스레드 | 최인수 | `software/hmi/main_window.py`, `controller.py` |
| 공정 시퀀서 | 10 ms | 최인수 | `software/control/sequencer.py`, `interlocks.py`, `alarms.py` |
| SIL 펌웨어 | 1 ms (온도 10 ms) | 고민수 · 통합 최인수 | `software/firmware_sil/firmware.py` |
| HW 안전 회로 | 1 ms | 고민수 | `hardware/wiring/sim/hw_interlock.py` |
| 플랜트 | 1 ms | 최인수 · 고민수 | `simulation/digital_twin/plant.py`, `hardware/specs/hw_params.json` |

## 3. 제어 로직 및 알고리즘

### 3.1 온도 루프 — 모델 피드포워드 + 2자유도 PID (10 ms)
목표 온도 $T_{set}$ 를 바로 쓰지 않고 궤적 $T_{ref}$ 로 바꿉니다. 목표에 가까워지면 기울기를 줄여(접근 시상수 $\tau_a = 2\ \mathrm{s}$) 히터에 쌓인 열로 넘치는 것을 막습니다.

$$
\dot T_{ref} = \mathrm{sat}\!\left(\frac{T_{set}-T_{ref}}{\Delta t},\ \pm \min\!\left(r_{max},\ \frac{|T_{set}-T_{ref}|}{\tau_a}\right)\right),\qquad r_{max} = 50\ {}^{\circ}\mathrm{C/s}
$$

피드포워드는 툴 열모델을 역산한 전력입니다 ($C = 15\ \mathrm{J/K}$, MACOR 단열 $G = 0.088\ \mathrm{W/K}$).

$$
P_{ff} = C\,\dot T_{ref} + G\,(T_{ref}-T_{amb}) + \varepsilon A \sigma \left(T_{ref}^4 - T_{amb}^4\right)
$$

PID 는 궤적 대신 **열전대가 실제로 보여 줄 값**(궤적을 열전대 지연 $\tau_{tc} = 0.3\ \mathrm{s}$ 만큼 늦춘 값)과 비교합니다. 승온 중 지연 때문에 생기는 오차가 적분에 쌓이지 않습니다 (T06: 오버슈트 21.3 → 1.1 °C).

$$
\tau_{tc}\,\dot T_{lag} = T_{ref} - T_{lag},\qquad
P = \mathrm{sat}_{[0,\ 1000\ \mathrm{W}]}\!\left(P_{ff} + K_p e + K_i\!\int\! e\,dt + K_d\,\dot e\right),\quad e = T_{lag} - T_{tc}
$$

$K_p = 15\ \mathrm{W/K}$, $K_i = 3\ \mathrm{W/(K\,s)}$, $K_d = 3\ \mathrm{W\,s/K}$ (`software/control/loops.py`).

### 3.2 하중 루프 — I-P 구조 (1 ms)
비례항을 측정값에만 걸어 설정값 계단에도 출력이 튀지 않습니다. 설정값은 0.5 s 램프, 적분은 포화 시 멈춤(anti-windup), 하중 제어 진입 시 현재 하중에서 출력 0 으로 시작(무충격 인계).

$$
v_z = \mathrm{sat}_{\pm 20\ \mathrm{mm/s}}\!\left(K_i \int (F_{ref} - F)\,dt - K_p\,F\right),\qquad
K_p = 4\times10^{-5}\ \frac{\mathrm{m/s}}{\mathrm{N}},\quad K_i = 6\times10^{-4}\ \frac{\mathrm{m/s}}{\mathrm{N\,s}}
$$

접촉 판정 0.3 N 에서 위치 제어(20 µm/s 하강) → 하중 제어로 넘깁니다 (T09). 중간고사 초기안(10 ms PI)은 통신 지연에서 발산해 1 ms I-P 로 바꿨습니다 (T03).

### 3.3 공정 시퀀스 (10 ms)
```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> LOADLOCK_PURGE: START
    LOADLOCK_PURGE --> REDUCTION: N₂ 퍼지 30 s
    REDUCTION --> ALIGN: 150 °C N₂/H₂ 4 % 환원 120 s
    ALIGN --> TACK: 정렬 오차 ±1 µm 이내
    ALIGN --> ALIGN: 재시도 (최대 3회)
    TACK --> PUMPDOWN: 상압 가접합 5 N
    PUMPDOWN --> BOND: 10⁻³ Torr (300 s 초과 A401)
    BOND --> COOL: 250 °C · 44 N · 30 min
    COOL --> UNLOAD: 100 °C 이하
    UNLOAD --> DONE: 예측 수율 계산
    DONE --> IDLE
    LOADLOCK_PURGE --> FAULT: 인터록 · 시간 초과
    REDUCTION --> FAULT
    ALIGN --> FAULT
    TACK --> FAULT
    PUMPDOWN --> FAULT
    BOND --> FAULT
    COOL --> FAULT
    FAULT --> IDLE: 알람 확인 → 원인 제거 → RESET
```

- **Q-time**: 환원 후 10 min 안에 본딩을 시작하지 못하면 A007(경고) → 재환원, 두 번째 초과는 A903(FAULT)
- **빨리감기**: 환원 · 본딩 유지 중이고 온도 ±2 °C · 하중 ±1 N 안일 때만 정상상태 구간을 건너뜀 (HMI 시연용, 단계마다 1회 기록)

### 3.4 인터록 — 3계층
| 계층 | 신호 | 동작 | 알람 |
|---|---|---|---|
| **HW SR1 정지군** | 비상정지 · 도어(로드락 · 뚜껑) · 과하중 90 N · SW 정지 요청 | 히터 전원 · 모터 STO · 가스 밸브 전원 차단 (SW 를 거치지 않음) | A001 · A002 · A005 (SW 정지 요청은 A010 같은 원인 알람으로 표시) |
| **HW SR2 가열 차단군** | 과열 TC2 430 °C(바이메탈) · 냉각수 < 1.0 L/min · H₂ 누설 | 히터 전원 차단 (H₂ 는 가스도), 모터는 유지 | A003 · A004 · A006 |
| **펌웨어 감시** | 과열 SW 410 °C · TC 편차 15 K · 과하중 SW 55 N(0.5 mm 후퇴) · 카메라 진입 중 헤드 z < 15 mm · 히터 감시(출력 0 인데 0.5 s 에 +30 K) · 통신 지연 | 해당 출력 정지, 히터 감시는 SW 정지 요청 → SR1 | A003 · A005 · A008 · A010 · A901 · A902 |
| **시퀀서** | Q-time · 단계 시간 초과(가열 · 정렬 3회 · 가접합 · 접촉 · 배기 · 냉각) · 툴 60 °C 이상 교체 잠금 · 루프 지연 · 예외 | 단계 전환 금지 · FAULT | A007 · A009 · A201–A202 · A301–A303 · A401 · A501 · A903 · A904 · A905 |

같은 히터 단락에서 히터 최고 온도: 서모스탯만 718 °C → + TC2 한계 477 °C → + 펌웨어 감시 320 °C (`simulation/sil`).

### 3.5 통신 지연 운용 규칙
펌웨어가 명령 왕복 시간을 매 틱 잽니다. **8 ms 초과 A901 경고, 11 ms 초과 A902 가압 거부**. 지연이 커지면 하중 루프가 발산(14 ms)하기 전에 가압 자체를 막습니다 (중간고사: 13 ms 불안정 계산만 있었음).

### 3.6 알람 · 복구
```mermaid
flowchart LR
    A["고장 발생"] --> B["알람 + FAULT<br/>HW 는 즉시 차단"]
    B --> C{"알람 확인"}
    C --> D{"원인 제거<br/>(도어 닫기 · 냉각수 복구 …)"}
    D --> E{"RESET"}
    E -- "확인 안 됨 · 원인 남음" --> R["거부<br/>'리셋 불가'"]
    R --> C
    E -- "OK" --> F["펌웨어 래치 해제<br/>→ 통신 지연 후 SR 리셋 펄스"]
    F --> G["IDLE (대기)"]
```
- 인터록이 아닌 사건성 알람(시간 초과 등)은 확인만으로 해소 (T13)
- 펌웨어 래치 알람은 래치 1회당 1건, RESET 직후 지연된 옛 상태로 다시 뜨지 않음 (T16 · T17)

### 3.7 비전 정렬
1. 플랫필드 보정 → 템플릿 NCC 로 L/R 마크 탐색
2. NCC 최대점 주변 3점 포물선으로 서브픽셀 보간: $\delta = \dfrac{c_{-1} - c_{+1}}{2\,(c_{-1} - 2c_0 + c_{+1})}$
3. 픽셀 → 스테이지 좌표 아핀 변환 $\begin{bmatrix}x\\y\end{bmatrix}_{\mu m} = A_{2\times3}\begin{bmatrix}u & v & 1\end{bmatrix}^{T}$ (최소제곱 캘리브레이션, 회전 · 전단 · 배율 오차 보정)
4. 상 · 하부 L/R 마크로 $\Delta x,\ \Delta y,\ \Delta\theta$ 계산 → ±1 µm 이내면 통과
- 합성 영상 200장에서 검출 오차 99.7 % 가 50 nm 이내 (T07)

### 3.8 수율 예측 — Liu (2015) 기반 Monte Carlo
혼합 배향 Cu 의 표면 확산계수 $D_s(T, f_{111})$ 로 공극을 메우는 데 필요한 시간을 구하고, 다이별 접합 면적률을 계산합니다.

$$
t_{req} = \frac{m\,R_q}{d_{111}}\cdot\frac{kT}{\gamma\Omega}\cdot\frac{r^2}{2D_s},\qquad
A = 1 - \exp\!\left(-K\,\frac{t}{t_{req}}\right)
$$

150 mm 웨이퍼 137 다이에 $R_q$ · $f_{111}$ · 온도 편차를 분포로 주어 반복 계산 → 면적률 기준 이상 다이 비율 = 예측 수율. 표준 레시피 93.4 %, $R_q$ 4.0 nm 12.9 %, 툴–척 $\Delta T$ 20 K 83.8 % (`software/yield_sim`).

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
| HW 설계 | Rev.A 도면 · 개념 안전 설계 | Rev.B 재모델링(78부품) · 간섭 0건 · SR1/SR2 2그룹 안전 회로 · 제어반 CP-1 | 1.2–1.4장 |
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
cu-hybrid-bonder/
├─ software/
│  ├─ control/        시퀀서 · 인터록 · 알람 · 레시피 · 제어 루프 · 런타임 · 로거 (최인수)
│  ├─ firmware_sil/   SIL 펌웨어 · 신호 규약 · SilBackend (고민수 · 통합 최인수)
│  ├─ hmi/            PySide6 HMI · 비전 · 수율 탭 (최인수)
│  ├─ vision/         합성 영상 · NCC 검출 · 아핀 캘리브레이션 (최인수)
│  ├─ yield_sim/      Liu 모델 · 웨이퍼 몬테카를로 (최인수, 중간고사 코드 모듈화)
│  └─ tests/          pytest 115개
├─ simulation/
│  ├─ digital_twin/   플랜트 모델 · 제어 시나리오
│  ├─ sil/            SIL 시나리오 · 교차 확인 9건 · 시퀀서 연결 11건 (results/)
│  └─ compare/        고도화 전후 비교 그림 (results/)
├─ hardware/          CAD · 2D 도면 · 배선 · 안전 회로 모델(17 테스트) · BOM · specs/hw_params.json (고민수)
├─ docs/              문서 (아래 표) · diagrams/ · report/
├─ tools/             create_issues.py · record_demo.py · hmi.spec · hmi_launcher.py
└─ midterm/           중간고사 원본 자료
```

| 문서 | 내용 |
|---|---|
| [`docs/interface_spec.md`](docs/interface_spec.md) | 신호 · 알람 · 모듈 인터페이스 규약 v0.6 (최인수 · 고민수 합의) |
| [`docs/sil_firmware_guide.md`](docs/sil_firmware_guide.md) | SIL 펌웨어 구조 · 주기 · 감시 로직 |
| [`docs/sil_crosscheck.md`](docs/sil_crosscheck.md) | HW 모델 ↔ SIL ↔ 시퀀서 교차 확인 결과 · 통합 수정 7건 |
| [`docs/upgrade_comparison.md`](docs/upgrade_comparison.md) | 고도화 전후 비교 14항목 · 그림 |
| [`docs/troubleshooting.md`](docs/troubleshooting.md) | 트러블슈팅 T01–T17 |
| [`docs/demo_script.md`](docs/demo_script.md) | 시연 영상 대본 8장면 |
| [`docs/release_notes_v1.0.md`](docs/release_notes_v1.0.md) | v1.0 릴리스 노트 |

## 8. 참고문헌
- Liu et al., Sci. Rep. (2015) — 저온 Cu–Cu 직접 접합
- Huang et al., Nanomaterials 13, 2490 (2023)
- Rebhan & Hingerl, J. Appl. Phys. 118, 135301 (2015)
