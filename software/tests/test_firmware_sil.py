"""SIL 펌웨어(작업 13) · 플랜트 연결(14) · 인터록 교차 확인(15) 테스트."""
import numpy as np
import pytest

from simulation.digital_twin.plant import Plant, PlantParams
from simulation.sil import scenarios as S
from simulation.sil.bus import Bus
from simulation.sil.runner import SilLoop
from software.firmware_sil import Firmware, FirmwareConfig, GuardConfig

OUT_KEYS = {"seq", "heater_duty", "chuck_heater_duty", "z_vel_cmd_mm_s", "gas_valve", "pump_on", "coolant_n2_on", "sw_stop_request"}


def _sensors():
    s = Plant(PlantParams(), seed=0).sensors()
    s.update(sr_stop_ok=True, sr_heat_ok=True)
    return s


# ---------- 13: 고정 주기 루프
def test_loop_periods_1ms_force_10ms_temp():
    fw = Firmware()
    s = _sensors()
    for _ in range(1000):
        fw.tick(s, {"mode": "TEMP_ONLY", "t_set_c": 250.0, "t_chuck_set_c": 25.0})
    assert fw.loop_calls["force"] == 1000
    assert fw.loop_calls["temp"] == 100


def test_tick_returns_spec_actuator_keys_and_bounds():
    fw = Firmware()
    a = fw.tick(_sensors(), {"mode": "TEMP_ONLY", "t_set_c": 250.0})
    assert OUT_KEYS <= set(a)
    assert 0.0 <= a["heater_duty"] <= 1.0


@pytest.mark.parametrize("mode", ["IDLE", "SAFE"])
def test_idle_and_safe_give_no_heat(mode):
    fw = Firmware()
    s = _sensors()
    for _ in range(50):
        a = fw.tick(s, {"mode": mode, "t_set_c": 300.0})
    assert a["heater_duty"] == 0.0


def test_heater_blocked_when_hw_cuts_heat():
    fw = Firmware()
    s = _sensors()
    s["sr_heat_ok"] = False
    for _ in range(100):
        a = fw.tick(s, {"mode": "TEMP_ONLY", "t_set_c": 250.0})
    assert a["heater_duty"] == 0.0


# ---------- 13 감시 (단위)
def test_sw_overtemp_guard():
    fw = Firmware()
    s = _sensors()
    s["tc_tool_c"] = 420.0
    s["tc_tool2_c"] = 420.0
    for _ in range(20):
        a = fw.tick(s, {"mode": "TEMP_ONLY", "t_set_c": 250.0})
    assert "A003" in fw.alarms and a["heater_duty"] == 0.0


def test_sw_overload_guard_retreats():
    fw = Firmware()
    s = _sensors()
    s["loadcell_n"] = 60.0
    for _ in range(20):
        a = fw.tick(s, {"mode": "FORCE_CTRL", "force_set_n": 44.0})
    assert "A005" in fw.alarms and a["z_vel_cmd_mm_s"] < 0


def test_guards_can_be_disabled_for_comparison():
    fw = Firmware(FirmwareConfig(guard=GuardConfig(enabled=False)))
    s = _sensors()
    s["loadcell_n"] = 60.0
    for _ in range(20):
        fw.tick(s, {"mode": "FORCE_CTRL", "force_set_n": 44.0})
    assert "A005" not in fw.alarms


# ---------- 14: 플랜트 연결 · 지연
def test_bus_delays_command_by_set_amount():
    bus = Bus(total_delay_s=0.005, dt_s=0.001)
    outs = [bus.command({"seq": i})["seq"] for i in range(20)]
    lag = 19 - outs[-1]
    assert 1 <= lag <= 5


def test_bond_cycle_closed_loop():
    _, m = S.run_bond_cycle(duration_s=30.0)
    assert m["alarms"] == {}
    assert m["temp_overshoot_c"] < 3.0
    assert m["force_hold_band_n"] < 0.5
    assert 4.0 <= m["rtt_ms"] <= 8.0


def test_delay_watchdog_refuses_pressing_above_limit():
    rows = {r["delay_ms"]: r for r in S.run_delay_sweep(delays_ms=(5, 12), guard=True)}
    assert rows[5]["alarms"] == {} and not rows[5]["stopped"]
    assert "A902" in rows[12]["alarms"] and rows[12]["stopped"]


# ---------- 15: SW ↔ HW 인터록 교차 확인
@pytest.mark.parametrize("case", S.FAULT_CASES, ids=[c[1] + ("_" + str(c[3].get("overload_extra_um", "")) if c[3] else "") for c in S.FAULT_CASES])
def test_fault_matches_interlock_spec(case):
    r = S.run_fault(case)
    assert r["pass"], (r["name"], r["checks"], r["observed"]["alarms"])


def test_sto_and_heater_within_hw_timing_budget():
    r = S.run_fault(S.FAULT_CASES[0])                 # 비상정지
    assert r["observed"]["sto_ms"] <= 26.0
    assert r["observed"]["heater_off_ms"] <= 37.0


def test_runaway_layers_reduce_peak():
    rows = S.run_runaway_layers()
    peaks = [r["heater_peak_c"] for r in rows]
    assert peaks[0] > peaks[1] > peaks[2]
    assert peaks[2] < 350.0
