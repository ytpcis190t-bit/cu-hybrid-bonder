"""공정 시퀀서 ↔ 장비(SIL 펌웨어 + 디지털 트윈) 사이의 신호 정의 — 인터페이스 규약 7장.

최인수(시퀀서·HMI)와 고민수(SIL 펌웨어)가 함께 import 하는 파일이다.
필드를 바꿀 때는 인터페이스 규약 버전을 올리고 PR 로 상대 승인을 받는다.

구조
    시퀀서 ──Setpoint──▶ MachineBackend ──(Sensors, FirmwareStatus)──▶ 시퀀서
    MachineBackend 안에서: SIL 펌웨어 tick(Sensors, Setpoint) → Actuators → 플랜트 step(Actuators) → Sensors
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Protocol


class Mode(str, Enum):
    """펌웨어 제어 모드 (규약 7.1)."""
    IDLE = "IDLE"              # 히터 OFF, Z 정지
    TEMP_ONLY = "TEMP_ONLY"    # 온도 루프만, Z 정지
    POSITION = "POSITION"      # Z 위치 제어 (+ t_set_c 가 있으면 온도 루프)
    FORCE_CTRL = "FORCE_CTRL"  # 하중 루프 (+ t_set_c 가 있으면 온도 루프)
    SAFE = "SAFE"              # 히터 차단, Z 후퇴, N₂ 냉각 ON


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


@dataclass
class Sensors:
    """장비 → 시퀀서 (규약 7.3). 로드셀·열전대 값은 잡음이 섞인 측정값."""
    t_s: float = 0.0
    loadcell_n: float = 0.0
    tc_tool_c: float = 25.0
    tc_tool2_c: float = 25.0               # 2중화 열전대
    tc_chuck_c: float = 25.0
    z_enc_mm: float = 0.0
    p_chamber_torr: float = 760.0
    coolant_lpm: float = 2.0
    door_closed: bool = True
    estop_ok: bool = True
    cam_inserted: bool = False
    h2_leak_ok: bool = True
    thermostat_ok: bool = True             # 히터 서모스탯 (430 °C 에서 열림)
    safety_relay_ok: bool = True           # 안전 릴레이 (6개 신호 직렬) — 떨어지면 히터 전원 차단 + STO


@dataclass
class Actuators:
    """펌웨어 → 플랜트 (규약 7.3). 시퀀서는 직접 쓰지 않는다."""
    heater_duty: float = 0.0
    chuck_heater_duty: float = 0.0
    z_vel_cmd_mm_s: float = 0.0
    gas_mode: GasMode = GasMode.OFF
    pump_on: bool = False
    coolant_n2_on: bool = False
    camera_in: bool = False
    sto_active: bool = False               # Z축 토크 차단


@dataclass
class FirmwareStatus:
    """펌웨어 → 시퀀서. HW 인터록이 실제로 동작했는지 알려 준다."""
    mode: Mode = Mode.IDLE
    hw_heater_cut: bool = False            # 서모스탯 430 °C, 비상정지, 냉각수 등으로 히터 전원 차단됨
    sto_active: bool = False
    hw_trips: tuple = ()                   # 작동한 HW 인터록 ID 들 (예: ("IL_ESTOP",))
    loop_overrun: bool = False             # 제어 주기 초과 (A901)


class MachineBackend(Protocol):
    """시퀀서가 기대하는 장비 인터페이스. 임시 대역(StubBackend)과 SIL 펌웨어가 같은 모양을 가진다.

    step() 는 dt_s(기본 1 ms) 만큼 장비를 진행시키고 최신 센서값과 펌웨어 상태를 돌려준다.
    """

    def step(self, dt_s: float, setpoint: Setpoint) -> "tuple[Sensors, FirmwareStatus]":
        ...

    def inject_fault(self, name: str) -> None:
        """데모용 고장 주입 (규약 4.2): door_open, overtemp, overload, coolant_low, cam_in, estop, h2_leak."""
        ...

    def clear_faults(self) -> None:
        """주입한 고장을 모두 없앤다."""
        ...

    def reset_safety(self) -> None:
        """안전 릴레이 재투입 (입력이 모두 정상일 때만 붙는다). 시퀀서 RESET 성공 시 호출."""
        ...
