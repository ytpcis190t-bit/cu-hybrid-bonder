"""인터록 판정 — 인터페이스 규약 8장.

HW 인터록(SR1: IL_ESTOP · IL_DOOR · IL_OVERLOAD 90 N / SR2: IL_OVERTEMP 430 °C · IL_COOLANT · IL_H2_LEAK)은
안전 릴레이가 히터·STO·가스를 직접 끊는다 (hardware/wiring/sim/hw_interlock.py, WIR_02).
펌웨어 감시(IL_OVERTEMP SW · IL_OVERLOAD 55 N · IL_CAM_HEAD · 히터 감시 · 통신 지연)는 1 ms 로 출력을 먼저 막는다.
시퀀서는 두 계층의 상태와 센서를 읽어 FAULT 로 가고 알람·로그를 남긴다. 임계값은 규약 v0.6 (HW 확정값).
"""
from dataclasses import dataclass

from software.firmware_sil.signals import FirmwareStatus, Sensors


@dataclass
class InterlockConfig:
    overtemp_c: float = 410.0           # SW 과열 기준 (HW 서모스탯은 430 °C)
    tc_mismatch_c: float = 15.0         # 2중 열전대 차이 (HW 확정)
    overload_n: float = 55.0            # SW 단 (HW 단 90 N 은 안전 릴레이 SR1)
    coolant_min_lpm: float = 1.0        # HW 확정 (정격 2.0 L/min, 규약 v0.4)
    cam_safe_z_mm: float = 15.0         # 카메라 진입 중 하강량 한계 (HW 확정, 다이–카메라 틈 2.5 mm 여유)
    tool_hot_c: float = 60.0


# 인터록 ID → 알람 코드
IL_ALARM = {
    "IL_ESTOP": "A001", "IL_DOOR": "A002", "IL_OVERTEMP": "A003", "IL_COOLANT": "A004",
    "IL_OVERLOAD": "A005", "IL_H2_LEAK": "A006", "IL_QTIME": "A007", "IL_CAM_HEAD": "A008",
    "IL_TOOL_HOT": "A009", "IL_HEATER_WATCH": "A010", "IL_DELAY": "A902",
}
# 펌웨어 감시 래치 이름 → 인터록 ID
FW_TRIP_IL = {"IL_OVERTEMP": "IL_OVERTEMP", "IL_OVERLOAD": "IL_OVERLOAD", "IL_CAM_HEAD": "IL_CAM_HEAD",
              "HEATER_WATCH": "IL_HEATER_WATCH", "DELAY": "IL_DELAY"}

ALL_IDS = list(IL_ALARM)


def evaluate(s: Sensors, fw: FirmwareStatus, cfg: InterlockConfig, *, running: bool, include_fw=True):
    """매 틱 호출. 작동한 인터록 {ID: 설명} 을 돌려준다 (Q-time, 툴 교체는 시퀀서가 따로 판정).

    running: 공정 진행 중 여부 (도어·냉각수는 진행 중에만 감시)
    include_fw: 펌웨어 감시 래치까지 포함할지. False 면 '지금 원인이 남아 있는지'만 본다 (RESET 판단용).
    """
    trips = {}
    for il in fw.hw_trips:                                   # 지금 열려 있는 HW 인터록 입력
        trips[il] = "HW 입력 개방"
    if include_fw:
        for t in fw.fw_trips:                                # 펌웨어 감시 래치 (1 ms, 1차 보호)
            if t in FW_TRIP_IL:
                trips.setdefault(FW_TRIP_IL[t], "펌웨어 감시")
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
            or "IL_OVERTEMP" in fw.hw_trips or s.bimetal_open:
        trips["IL_OVERTEMP"] = f"툴 {s.tc_tool_c:.1f} / {s.tc_tool2_c:.1f} °C"
    if s.loadcell_n > cfg.overload_n:
        trips["IL_OVERLOAD"] = f"{s.loadcell_n:.1f} N"
    if s.cam_inserted and s.z_enc_mm > cfg.cam_safe_z_mm:
        trips["IL_CAM_HEAD"] = f"Z {s.z_enc_mm:.1f} mm"
    return trips


def status_table(trips):
    """HMI 표시용 {ID: "OK"/"TRIP"}."""
    return {i: ("TRIP" if i in trips else "OK") for i in ALL_IDS}
