"""인터록 판정 — 인터페이스 규약 8장.

HW 인터록(IL_ESTOP, IL_DOOR, IL_COOLANT, IL_H2_LEAK, IL_OVERTEMP 의 HW 부분)은 실제로는 회로가
히터를 끊는다. 여기서는 같은 신호를 읽어 시퀀서가 FAULT 로 가고 알람·로그를 남기게 한다.
임계값은 고민수 회로도 기준으로 확정되면 InterlockConfig 만 바꾸면 된다.
"""
from dataclasses import dataclass

from software.firmware_sil.signals import FirmwareStatus, Sensors


@dataclass
class InterlockConfig:
    overtemp_c: float = 410.0           # SW 과열 기준 (HW 서모스탯은 430 °C)
    tc_mismatch_c: float = 15.0         # 2중 열전대 차이 [확인]
    overload_n: float = 55.0            # [확인]
    coolant_min_lpm: float = 0.5        # [확인]
    cam_safe_z_mm: float = 40.0         # 카메라 진입 중 헤드가 내려가도 되는 최대 Z [확인]
    tool_hot_c: float = 60.0


# 인터록 ID → 알람 코드
IL_ALARM = {
    "IL_ESTOP": "A001", "IL_DOOR": "A002", "IL_OVERTEMP": "A003", "IL_COOLANT": "A004",
    "IL_OVERLOAD": "A005", "IL_H2_LEAK": "A006", "IL_QTIME": "A007", "IL_CAM_HEAD": "A008",
    "IL_TOOL_HOT": "A009",
}

ALL_IDS = list(IL_ALARM)


def evaluate(s: Sensors, fw: FirmwareStatus, cfg: InterlockConfig, *, running: bool):
    """매 틱 호출. 작동한 인터록 {ID: 설명} 을 돌려준다 (Q-time, 툴 교체는 시퀀서가 따로 판정).

    running: 공정 진행 중 여부 (도어·냉각수는 진행 중에만 감시)
    """
    trips = {}
    if not s.estop_ok or "IL_ESTOP" in fw.hw_trips:
        trips["IL_ESTOP"] = "비상정지"
    if not s.h2_leak_ok or "IL_H2_LEAK" in fw.hw_trips:
        trips["IL_H2_LEAK"] = "H₂ 감지"
    if running and not s.door_closed:
        trips["IL_DOOR"] = "도어 열림"
    if running and s.coolant_lpm < cfg.coolant_min_lpm:
        trips["IL_COOLANT"] = f"{s.coolant_lpm:.2f} L/min"
    hot = max(s.tc_tool_c, s.tc_tool2_c)
    if hot > cfg.overtemp_c or abs(s.tc_tool_c - s.tc_tool2_c) > cfg.tc_mismatch_c \
            or "IL_OVERTEMP" in fw.hw_trips:
        trips["IL_OVERTEMP"] = f"툴 {s.tc_tool_c:.1f} / {s.tc_tool2_c:.1f} °C"
    if s.loadcell_n > cfg.overload_n:
        trips["IL_OVERLOAD"] = f"{s.loadcell_n:.1f} N"
    if s.cam_inserted and s.z_enc_mm > cfg.cam_safe_z_mm:
        trips["IL_CAM_HEAD"] = f"Z {s.z_enc_mm:.1f} mm"
    return trips


def status_table(trips):
    """HMI 표시용 {ID: "OK"/"TRIP"}."""
    return {i: ("TRIP" if i in trips else "OK") for i in ALL_IDS}
