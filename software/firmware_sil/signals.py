"""공정 시퀀서 ↔ 장비(SIL 펌웨어 + HW 인터록 + 디지털 트윈) 사이의 신호 정의 — 인터페이스 규약 7장 (v0.6).

최인수(시퀀서·HMI)와 고민수(SIL 펌웨어·HW)가 함께 import 하는 파일이다.
필드를 바꿀 때는 인터페이스 규약 버전을 올리고 PR 로 상대 승인을 받는다.

구조 (규약 7.4)
    시퀀서 ──Setpoint──▶ MachineBackend(SilBackend) ──(Sensors, FirmwareStatus)──▶ 시퀀서
    SilBackend 안에서 1 ms 마다:
        센서(통신 지연) → Firmware.tick() → 명령(통신 지연) → HwInterlock.tick() → Plant.step()

펌웨어 · HW 인터록 · 플랜트 내부는 dict 로 주고받고(고민수 SIL4), 시퀀서와의 경계에서만 이 dataclass 로 바꾼다.
"""
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Protocol


class Mode(str, Enum):
    """펌웨어 제어 모드 (규약 7.1)."""
    IDLE = "IDLE"              # 히터 OFF, Z 정지
    TEMP_ONLY = "TEMP_ONLY"    # 온도 루프만, Z 정지
    POSITION = "POSITION"      # Z 위치 제어 (+ t_set_c 가 있으면 온도 루프)
    FORCE_CTRL = "FORCE_CTRL"  # 하중 루프 (+ t_set_c 가 있으면 온도 루프)
    SAFE = "SAFE"              # 히터 차단, (가압 중이었으면) 0.5 mm 후퇴, N₂ 냉각 ON, 카메라 후퇴


class GasMode(str, Enum):
    OFF = "OFF"
    N2_PURGE = "N2_PURGE"
    N2H2_4PCT = "N2H2_4PCT"


@dataclass
class Setpoint:
    """시퀀서 → 펌웨어 (규약 7.1). 시퀀서가 10 ms 마다 새로 보낸다."""
    mode: Mode = Mode.IDLE
    t_set_c: Optional[float] = None        # 툴 온도 목표. None 이면 히터 OFF
    t_chuck_set_c: Optional[float] = None  # 척 온도 목표. None 이면 척 히터 OFF
    force_set_n: float = 0.0               # FORCE_CTRL 에서 하중 목표
    z_set_mm: float = 0.0                  # POSITION 에서 Z 목표 (상한 원점, 아래 +)
    gas_mode: GasMode = GasMode.OFF
    pump_on: bool = False
    coolant_n2_on: bool = False
    camera_in: bool = False                # 2시야 카메라 진입 명령

    def to_dict(self):
        """펌웨어(dict 입력)용. None 온도는 히터 OFF 와 같도록 25 °C 로 둔다 (모드가 히터를 켜지 않음)."""
        return {"mode": self.mode.value, "t_set_c": 25.0 if self.t_set_c is None else self.t_set_c,
                "t_chuck_set_c": 25.0 if self.t_chuck_set_c is None else self.t_chuck_set_c,
                "force_set_n": self.force_set_n, "z_set_mm": self.z_set_mm,
                "gas_mode": self.gas_mode.value, "pump_on": self.pump_on,
                "coolant_n2_on": self.coolant_n2_on, "camera_in": self.camera_in,
                "heater_enable": self.t_set_c is not None}


@dataclass
class Sensors:
    """장비 → 시퀀서 (규약 7.3). 로드셀·열전대 값은 잡음 · 통신 지연이 섞인 측정값."""
    t_s: float = 0.0
    loadcell_n: float = 0.0
    tc_tool_c: float = 25.0
    tc_tool2_c: float = 25.0               # 2중화 열전대 (HW 한계 제어기 TC2 와 같은 열전대)
    tc_chuck_c: float = 25.0
    z_enc_mm: float = 0.0
    p_chamber_torr: float = 760.0
    coolant_lpm: float = 2.0
    door1_closed: bool = True              # 로드락 문
    door2_closed: bool = True              # 챔버 뚜껑
    door_closed: bool = True               # door1 and door2 (v0.3 이름 호환)
    estop_ok: bool = True
    cam_inserted: bool = False
    h2_leak_ok: bool = True
    bimetal_open: bool = False             # 바이메탈 서모스탯 (히터 블록 430 °C 에서 열림)
    sr_stop_ok: bool = True                # 안전 릴레이 SR1 정지군 출력 (읽기 전용)
    sr_heat_ok: bool = True                # 안전 릴레이 SR2 가열 차단군 출력 (읽기 전용)
    k_feedback_ok: bool = True             # K1 · K2 용착 감시
    sto_state: bool = False                # 서보 STO 상태
    cmd_seq_echo: int = 0                  # 플랜트가 마지막으로 받은 명령 번호 (왕복 지연 측정)

    @property
    def safety_relay_ok(self):             # v0.5 이름 호환 (HMI)
        return self.sr_stop_ok and self.sr_heat_ok

    @property
    def thermostat_ok(self):               # v0.5 이름 호환
        return not self.bimetal_open


@dataclass
class Actuators:
    """펌웨어 출력 키 (규약 7.3). 실제로는 dict 로 주고받는다. STO 는 안전 릴레이만 건다 (v0.4)."""
    seq: int = 0                           # 명령 번호 → 플랜트가 cmd_seq_echo 로 돌려줌
    heater_duty: float = 0.0
    chuck_heater_duty: float = 0.0
    z_vel_cmd_mm_s: float = 0.0
    gas_valve: str = "OFF"
    pump_on: bool = False
    coolant_n2_on: bool = False
    camera_in: bool = False
    sw_stop_request: bool = False          # SW 정지 요청 → SR1 입력 (히터 감시 A010 등)


@dataclass
class FirmwareStatus:
    """장비 → 시퀀서. 펌웨어 감시와 HW 인터록이 실제로 동작했는지 알려 준다."""
    mode: Mode = Mode.IDLE
    hw_heater_cut: bool = False            # K1 · K2 개방 (히터 전원 없음)
    sto_active: bool = False               # STO (Z 토크 없음, 브레이크 정지)
    gas_power: bool = True                 # Q3 가스 밸브 전원
    hw_trips: tuple = ()                   # 지금 열려 있는 HW 인터록 입력 (예: ("IL_DOOR",)) — 원인이 남아 있는지
    hw_latched: tuple = ()                 # 래치된 HW 트립 (리셋 전까지 유지)
    fw_trips: tuple = ()                   # 펌웨어 감시 래치 (IL_OVERTEMP, IL_OVERLOAD, IL_CAM_HEAD, HEATER_WATCH, DELAY)
    fw_alarms: tuple = ()                  # 펌웨어가 올린 알람 코드 (A003, A005, A008, A010, A901, A902)
    rtt_ms: float = 0.0                    # 명령 왕복 지연
    loop_overrun: bool = False             # 제어 주기 초과 (A904)
    relay_msg: str = ""                    # 안전 릴레이 상태 문구 (리셋 거부 사유 등)


class MachineBackend(Protocol):
    """시퀀서가 기대하는 장비 인터페이스 (규약 7.4)."""

    def step(self, dt_s: float, setpoint: Setpoint) -> "tuple[Sensors, FirmwareStatus]":
        ...

    def inject_fault(self, name: str) -> None:
        """데모용 고장 주입 (규약 4.2): door_open, estop, coolant_low, h2_leak, heater_short(=overtemp),
        tc_drift, overload_sw(58 N), overload(104 N), cam_in."""
        ...

    def clear_faults(self) -> None:
        """주입한 고장 원인을 모두 없앤다 (도어 닫음, 냉각수 복구 …). 안전 릴레이는 리셋 전까지 꺼진 채."""
        ...

    def reset_safety(self) -> None:
        """안전 릴레이 리셋 버튼 + 펌웨어 감시 래치 해제. 시퀀서 RESET 성공 시 호출."""
        ...
