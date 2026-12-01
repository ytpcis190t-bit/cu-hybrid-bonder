"""HW 인터록 고장 주입 시험 — 인터페이스 규약 8장 HW 항목과 WIR_02 회로를 확인한다.

python -m pytest hardware/wiring/sim/test_hw_interlock.py -q
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hw_interlock as H  # noqa: E402


def run(hw, sensors, n=200, reset=False, sw_stop=False):
    out = st = None
    for i in range(n):
        out, st = hw.tick(sensors, H.normal_act(), reset=(reset and i == 0), sw_stop_request=sw_stop)
    return out, st


def tripped(**kw):
    hw = H.powered()
    s = H.normal_sensors()
    s.update(kw)
    out, st = run(hw, s)
    return hw, s, out, st


# ---- 정상 상태
def test_normal_powered():
    hw = H.powered()
    out, st = run(hw, H.normal_sensors())
    assert st["heater_power"] and st["gas_power"] and not st["sto_state"]
    assert out == H.normal_act() and st["alarms"] == []


def test_no_output_before_reset():
    hw = H.HwInterlock()
    out, st = run(hw, H.normal_sensors())
    assert out["heater_duty"] == 0 and st["sto_state"] and "리셋 대기" in st["msg"]["SR1"]


# ---- SR1 정지군: 히터 · 가스 · STO 모두
def test_estop():
    _, _, out, st = tripped(estop_ok=False)
    assert st["interlocks"]["IL_ESTOP"] == "TRIP" and "A001" in st["alarms"]
    assert out["heater_duty"] == 0 and out["z_vel_cmd_mm_s"] == 0 and out["gas_valve"] == "OFF" and st["sto_state"]


def test_door():
    _, _, out, st = tripped(door2_closed=False)
    assert st["interlocks"]["IL_DOOR"] == "TRIP" and "A002" in st["alarms"]
    assert out["heater_duty"] == 0 and st["sto_state"]


def test_overload_hw_only_above_90n():
    _, _, out, st = tripped(loadcell_n=55.5)            # 55 N 는 SW 인터록 몫 — HW는 그대로
    assert st["interlocks"]["IL_OVERLOAD"] == "OK" and st["heater_power"]
    _, _, out, st = tripped(loadcell_n=91.0)
    assert st["interlocks"]["IL_OVERLOAD"] == "TRIP" and "A005" in st["alarms"] and st["sto_state"]


def test_sw_stop_request_drives_sto():
    hw = H.powered()
    out, st = run(hw, H.normal_sensors(), sw_stop=True)
    assert st["sto_state"] and out["heater_duty"] == 0 and st["alarms"] == []


# ---- SR2 가열 차단군: 히터만, Z 는 살아 있음
def test_overtemp_keeps_z():
    _, _, out, st = tripped(tc_tool2_c=431.0)
    assert st["interlocks"]["IL_OVERTEMP"] == "TRIP" and "A003" in st["alarms"]
    assert out["heater_duty"] == 0 and out["chuck_heater_duty"] == 0
    assert not st["sto_state"] and out["z_vel_cmd_mm_s"] == H.normal_act()["z_vel_cmd_mm_s"]


def test_overtemp_bimetal_alone():
    _, _, out, st = tripped(bimetal_open=True)
    assert st["interlocks"]["IL_OVERTEMP"] == "TRIP" and out["heater_duty"] == 0


def test_coolant():
    _, _, out, st = tripped(coolant_lpm=0.9)
    assert st["interlocks"]["IL_COOLANT"] == "TRIP" and "A004" in st["alarms"]
    assert out["heater_duty"] == 0 and not st["sto_state"] and out["gas_valve"] != "OFF"


def test_h2_leak_closes_gas():
    _, _, out, st = tripped(h2_leak_ok=False)
    assert st["interlocks"]["IL_H2_LEAK"] == "TRIP" and "A006" in st["alarms"]
    assert out["heater_duty"] == 0 and out["gas_valve"] == "OFF" and not st["sto_state"]


# ---- 리셋 규칙
def test_no_auto_restart():
    hw, s, _, _ = tripped(door1_closed=False)
    s["door1_closed"] = True
    out, st = run(hw, s)
    assert out["heater_duty"] == 0 and st["sto_state"]


def test_reset_rejected_while_cause_present():
    hw, s, _, _ = tripped(coolant_lpm=0.5)
    out, st = run(hw, s, reset=True)
    assert out["heater_duty"] == 0 and st["interlocks"]["IL_COOLANT"] == "TRIP"


def test_reset_after_cause_cleared():
    hw, s, _, _ = tripped(estop_ok=False)
    s["estop_ok"] = True
    out, st = run(hw, s, reset=True)
    assert st["heater_power"] and not st["sto_state"] and st["alarms"] == []


def test_single_channel_open_trips_and_blocks_reset():
    hw = H.powered()
    s = H.normal_sensors()
    s.update(estop_ok_a=False, estop_ok_b=True)            # 한 채널만 열림 (배선 단선)
    out, st = run(hw, s)
    assert out["heater_duty"] == 0 and st["sto_state"]
    s.update(estop_ok_a=True)
    out, st = run(hw, s, reset=True)
    assert out["heater_duty"] == 0 and "불일치" in st["msg"]["SR1"]


def test_contactor_weld_blocks_reset():
    hw, s, _, _ = tripped(door1_closed=False)
    hw.k1_weld = True
    s["door1_closed"] = True
    out, st = run(hw, s, reset=True)
    assert not st["heater_power"] and "용착" in st["msg"]["SR1"]


def test_weld_single_fault_still_cuts_heater():
    hw = H.powered()
    hw.k1_weld = True                                       # K1 용착 상태에서 비상정지 → K2가 끊는다
    s = H.normal_sensors()
    s["estop_ok"] = False
    out, st = run(hw, s)
    assert out["heater_duty"] == 0 and not st["heater_power"]


# ---- 응답 시간 (부록 A8 · 영상 ⑤: 35 ms)
def test_estop_timing():
    hw = H.powered()
    s = H.normal_sensors()
    s["estop_ok"] = False
    t0 = hw.t
    t_heat = t_sto = None
    for _ in range(100):
        out, st = hw.tick(s, H.normal_act())
        if t_sto is None and st["sto_state"]:
            t_sto = hw.t - t0
        if t_heat is None and not st["heater_power"]:
            t_heat = hw.t - t0
    assert t_sto <= 0.026 and t_heat <= 0.037
