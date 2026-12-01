"""SIL 시나리오: 정상 본딩 사이클 · 통신 지연 · 고장 주입(인터록 교차 확인) · 과열 폭주 보호 계층.

공정 시퀀서(작업 6번)가 아직 없어서, 여기서는 시간표(schedule)로 설정값을 준다.
본딩 유지 시간은 30 min 대신 10 s 로 줄였다 (규약 3.3: 플랜트·펌웨어 계산은 1 ms 틱 그대로).
"""
from dataclasses import replace

import numpy as np

from simulation.digital_twin.plant import PlantParams
from software.firmware_sil import FirmwareConfig, GuardConfig

from .runner import SilLoop

T_HEAT, T_APPROACH, T_FORCE, T_COOL = 0.5, 12.0, 15.0, 27.0
BOND = dict(t_set_c=250.0, t_chuck_set_c=250.0, force_set_n=44.0, pump_on=True)


def bond_schedule(bond=BOND, t_heat=T_HEAT, t_appr=T_APPROACH, t_force=T_FORCE, t_cool=T_COOL):
    def sp(t):
        if t < t_heat:
            return {"mode": "IDLE"}
        if t < t_appr:
            return {"mode": "TEMP_ONLY", **bond}
        if t < t_force:
            return {"mode": "POSITION", "z_set_mm": 59.5, **bond}
        if t < t_cool:
            return {"mode": "FORCE_CTRL", **bond}
        return {"mode": "POSITION", "z_set_mm": 5.0, "t_set_c": 25.0, "t_chuck_set_c": 25.0, "coolant_n2_on": True}
    return sp


def plant_preheated(**kw):
    return PlantParams(chuck_t0_c=250.0, **kw)


# ------------------------------------------------------------------ 1. 정상 본딩 사이클
def run_bond_cycle(delay_s=0.005, seed=0, duration_s=75.0):
    r = SilLoop(delay_s, seed=seed, plant_params=plant_preheated()).run(bond_schedule(), duration_s)
    L = r.log
    t = L["t"]
    contact = float(t[np.argmax(L["force"] > 1.0)])
    hold = (t >= contact + 2.0) & (t < T_COOL)
    heat = (t >= T_HEAT) & (t < T_APPROACH)
    reach = float(t[np.argmax((t > T_HEAT) & (L["t_tool"] >= 249.0))])
    cool_end = float(t[np.argmax((t > T_COOL) & (L["t_tool"] <= 100.0))]) if np.any((t > T_COOL) & (L["t_tool"] <= 100)) else None
    m = {
        "delay_ms": delay_s * 1e3,
        "t_reach_249c_s": reach - T_HEAT,
        "temp_overshoot_c": float(L["t_tool"][heat].max() - 250.0),
        "temp_hold_band_c": float(np.abs(L["t_tool"][(t >= 10.0) & (t < T_COOL)] - 250.0).max()),
        "contact_t_s": contact,
        "force_overshoot_n": float(L["force"][(t >= contact) & (t < T_COOL)].max() - 44.0),
        "force_hold_band_n": float(np.abs(L["force"][hold] - 44.0).max()),
        "cool_250_to_100_s": (cool_end - T_COOL) if cool_end else None,
        "alarms": r.alarms, "hw_trips": r.hw_trips, "fw_trips": r.fw_trips,
        "rtt_ms": float(L["rtt_ms"][-1]),
    }
    return r, m


# ------------------------------------------------------------------ 2. 통신 지연 (작업 14번)
def run_delay_sweep(delays_ms=(2, 5, 8, 10, 12, 13, 14), guard=True, seed=0):
    rows = []
    for d in delays_ms:
        cfg = FirmwareConfig(guard=GuardConfig(enabled=guard))
        sched = bond_schedule(dict(BOND, t_set_c=25.0, t_chuck_set_c=25.0), t_heat=0.2, t_appr=0.3, t_force=3.5, t_cool=99)
        r = SilLoop(d / 1000, seed=seed, fw_cfg=cfg, plant_params=PlantParams(z0_mm=59.0)).run(sched, 8.0, log_every=1)
        L = r.log
        t = L["t"]
        c = t[np.argmax(L["force"] > 1.0)] if np.any(L["force"] > 1.0) else np.nan
        after = t >= c
        late = t >= 6.0
        f = L["force"]
        diverged = bool(np.any(~np.isfinite(f)) or np.abs(f[late] - 44).max() > 5.0)
        rows.append({"delay_ms": d, "guard": guard, "force_overshoot_n": float(np.nanmax(f[after]) - 44.0) if np.any(after) else None,
                     "force_hold_band_n": float(np.abs(f[late] - 44.0).max()), "diverged": diverged,
                     "rtt_ms": float(L["rtt_ms"][-1]), "alarms": r.alarms, "stopped": "DELAY" in r.fw_trips,
                     "_t": t, "_f": f})
    return rows


# ------------------------------------------------------------------ 3. 고장 주입 → 인터록 교차 확인 (작업 15번)
# 기대 동작: 인터페이스 규약 8장 + 회로도 WIR_02 (SR1 정지군 / SR2 가열 차단군)
FAULT_CASES = [
    # 이름, 고장, 주입 시각, 플랜트 파라미터, 기대
    ("비상정지", "estop", 20.0, {}, dict(layer="HW SR1", il="IL_ESTOP", alarm="A001", heater_off=True, sto=True, gas_off=True)),
    ("도어 열림", "door_open", 20.0, {}, dict(layer="HW SR1", il="IL_DOOR", alarm="A002", heater_off=True, sto=True, gas_off=True)),
    ("과하중 58 N (SW 단)", "overload", 20.0, {"overload_extra_um": 7.0},
     dict(layer="SW 펌웨어", il="IL_OVERLOAD", alarm="A005", heater_off=False, sto=False, gas_off=False, retreat=True)),
    ("과하중 104 N (HW 단)", "overload", 20.0, {"overload_extra_um": 30.0},
     dict(layer="HW SR1", il="IL_OVERLOAD", alarm="A005", heater_off=True, sto=True, gas_off=True)),
    ("냉각수 부족", "coolant_low", 20.0, {}, dict(layer="HW SR2", il="IL_COOLANT", alarm="A004", heater_off=True, sto=False, gas_off=False, z_kept=True)),
    ("H2 누설", "h2_leak", 20.0, {}, dict(layer="HW SR2", il="IL_H2_LEAK", alarm="A006", heater_off=True, sto=False, gas_off=True, z_kept=True)),
    ("열전대 열화 (TC1 −25 °C)", "tc_drift", 20.0, {}, dict(layer="SW 펌웨어", il="IL_OVERTEMP", alarm="A003", heater_off=True, sto=False, gas_off=False, retreat=True)),
    ("히터 MOSFET 단락", "heater_short", 20.0, {}, dict(layer="SW 감시 → HW SR1", il="HEATER_WATCH", alarm="A010", heater_off=True, sto=True, gas_off=True)),
    ("하강 중 카메라 진입", "cam_in", 12.3, {}, dict(layer="SW 펌웨어", il="IL_CAM_HEAD", alarm="A008", heater_off=False, sto=False, gas_off=False, z_stop_mm=15.0)),
]


def run_fault(case, seed=0, delay_s=0.005):
    name, fault, t_inj, kw, exp = case
    r = SilLoop(delay_s, seed=seed, plant_params=plant_preheated()).run(bond_schedule(), t_inj + 6.0, faults=[(t_inj, fault, kw)], log_every=1)
    L = r.log
    t = L["t"]
    post = t >= t_inj
    # 히터 차단 = HW 전원 차단(SR 접점) 우선, 없으면 펌웨어 출력 0 이 끝까지 유지(SW 정지)
    hw_off = ~L["heat_power"].astype(bool)
    n_end = int(0.5 / (t[1] - t[0]))
    if np.any(hw_off[post]):
        heat_off_t, heat_by = float(t[post][np.argmax(hw_off[post])] - t_inj), "HW"
    elif not np.any(L["duty"][-n_end:] > 0):
        nz = np.where(post & (L["duty"] > 0))[0]
        heat_off_t, heat_by = float(t[nz[-1] + 1] - t_inj) if len(nz) else 0.0, "SW"
    else:
        heat_off_t, heat_by = None, None
    sto_t = float(t[post][np.argmax(L["sto"][post])] - t_inj) if np.any(L["sto"][post]) else None
    gas_off = bool(np.any(~L["gas_power"][post].astype(bool)))
    obs = {
        "alarms": r.alarms, "hw_trips": r.hw_trips, "fw_trips": r.fw_trips,
        "heater_off": heat_off_t is not None, "heater_off_by": heat_by, "heater_off_ms": None if heat_off_t is None else heat_off_t * 1e3,
        "sto": sto_t is not None, "sto_ms": None if sto_t is None else sto_t * 1e3, "gas_off": gas_off,
        "force_peak_n": float(L["force"][post].max()), "force_end_n": float(L["force"][-1]),
        "z_change_mm": float(L["z"][-1] - L["z"][post][0]), "z_end_mm": float(L["z"][-1]),
        "t_tool_peak_c": float(L["t_tool"][post].max()),
    }
    ok = {
        "alarm": exp["alarm"] in r.alarms,
        "heater": obs["heater_off"] == exp["heater_off"],
        "sto": obs["sto"] == exp["sto"],
        "gas": obs["gas_off"] == exp["gas_off"],
    }
    if exp.get("retreat"):
        ok["retreat"] = obs["z_change_mm"] < -0.3 and obs["force_end_n"] < 1.0
    if exp.get("z_kept"):
        ok["z_kept"] = abs(obs["force_end_n"] - 44.0) < 2.0
    if exp.get("z_stop_mm"):
        ok["z_stop"] = abs(obs["z_end_mm"] - exp["z_stop_mm"]) < 0.5
    if exp["layer"].startswith("HW"):
        ok["hw_il"] = exp["il"] in r.hw_trips
    return {"name": name, "fault": fault, "t_inj": t_inj, "expected": exp, "observed": obs, "checks": ok,
            "pass": all(ok.values()), "_log": L}


def run_fault_matrix(seed=0):
    return [run_fault(c, seed) for c in FAULT_CASES]


# ------------------------------------------------------------------ 4. 과열 폭주 보호 계층 (SIL 재확인)
def run_runaway_layers(seed=0):
    sched = bond_schedule(dict(BOND, force_set_n=0.0), t_appr=99, t_force=99, t_cool=99)
    layers = [
        ("바이메탈 서모스탯만", FirmwareConfig(guard=GuardConfig(enabled=False)), {"IL_OVERTEMP.hw_trip_c": 1e9}),
        ("+ TC2 한계 제어기 430 °C", FirmwareConfig(guard=GuardConfig(enabled=False)), {}),
        ("+ 펌웨어 히터 감시 (SW)", FirmwareConfig(), {}),
    ]
    out = []
    for name, cfg, hw in layers:
        r = SilLoop(0.005, seed=seed, fw_cfg=cfg, plant_params=plant_preheated(), hw_overrides=hw).run(
            sched, 40.0, faults=[(10.0, "heater_short", {})])
        L = r.log
        out.append({"layer": name, "heater_peak_c": float(L["t_heater"].max()), "tool_peak_c": float(L["t_tool"].max()),
                    "alarms": r.alarms, "hw_trips": r.hw_trips, "_t": L["t"], "_th": L["t_heater"], "_tt": L["t_tool"]})
    return out
