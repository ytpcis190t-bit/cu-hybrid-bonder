"""작업 15번 확장 — 시퀀서 연결 상태에서 인터록 교차 확인 + 복구 절차 확인.

고민수 교차 확인(scenarios.run_fault_matrix)은 시간표 설정값으로 펌웨어 · HW 인터록만 봤다.
여기서는 실제 공정(시퀀서 + SilBackend)을 본딩 유지까지 진행한 뒤 같은 고장을 넣고,
  1) 시퀀서가 FAULT 로 가는지, 알람 코드 · HMI 인터록 표시가 맞는지
  2) 담당 계층(SR1 / SR2 / 펌웨어)의 동작이 규약과 같은지
  3) 알람 확인 → 원인 제거 → RESET 으로 IDLE · 안전 릴레이 정상까지 돌아오는지
를 본다. 시퀀서 전용 인터록(IL_QTIME, IL_TOOL_HOT)도 함께 확인해 11종을 채운다.

실행:  python -m simulation.sil.sequencer_check [출력 JSON]
"""
import copy
import json
import sys
import time

from software.control.aligner import PerfectAligner
from software.control.recipe import Cmd, Recipe
from software.control.runtime import ProcessRuntime
from software.control.sequencer import ProcessSequencer, Step
from software.firmware_sil.backend import SilBackend

FAST = dict(purge_time_s=2, reduce_time_s=10, bond_time_min=5.0)

# 이름, 고장, 인터록 ID, 알람, 기대 계층 동작
CASES = [
    ("비상정지", "estop", "IL_ESTOP", "A001", dict(layer="HW SR1", heater_cut=True, sto=True, gas_off=True)),
    ("도어 열림", "door_open", "IL_DOOR", "A002", dict(layer="HW SR1", heater_cut=True, sto=True, gas_off=True)),
    ("과하중 58 N", "overload_sw", "IL_OVERLOAD", "A005", dict(layer="펌웨어 (55 N)", heater_cut=False, sto=False, retract=True)),
    ("과하중 104 N", "overload", "IL_OVERLOAD", "A005", dict(layer="HW SR1 (90 N)", heater_cut=True, sto=True, gas_off=True)),
    ("냉각수 부족", "coolant_low", "IL_COOLANT", "A004", dict(layer="HW SR2", heater_cut=True, sto=False, gas_off=False)),
    ("H₂ 누설", "h2_leak", "IL_H2_LEAK", "A006", dict(layer="HW SR2", heater_cut=True, sto=False, gas_off=True)),
    ("열전대 열화", "tc_drift", "IL_OVERTEMP", "A003", dict(layer="펌웨어 (TC 차 15 °C)", heater_cut=False, sto=False, retract=True)),
    ("히터 MOSFET 단락", "heater_short", "IL_HEATER_WATCH", "A010", dict(layer="펌웨어 → HW SR1", heater_cut=True, sto=True, gas_off=True)),
    ("카메라 오진입", "cam_in", "IL_CAM_HEAD", "A008", dict(layer="펌웨어", heater_cut=False, sto=False, retract=True)),
]


def _runtime(seed=0):
    seq = ProcessSequencer(Recipe(name="xcheck", **FAST), aligner=PerfectAligner())
    return ProcessRuntime(SilBackend(seed=seed), seq)


def _codes(rt):
    return {a["code"] for a in rt.seq.alarms.visible()}


def _recover(rt, max_s=120.0):
    """알람 확인 → 원인 제거 → RESET 을 1 s 마다 시도. 성공까지 걸린 모의 시간 [s] (실패 시 None)."""
    t0 = rt.t_s
    rt.command(Cmd.ACK_ALARM)
    rt.command(Cmd.CLEAR_FAULTS)
    while rt.t_s - t0 < max_s:
        rt.run_for(1.0)
        rt.command(Cmd.ACK_ALARM)
        ok, _ = rt.command(Cmd.RESET)
        if ok:
            rt.run_for(0.1)
            if rt.sensors.safety_relay_ok and not rt.fw.sto_active and rt.seq.step == Step.IDLE:
                return rt.t_s - t0
    return None


def check_case(base, case):
    name, fault, il, alarm, exp = case
    rt = copy.deepcopy(base)
    z0, f0 = rt.sensors.z_enc_mm, rt.sensors.loadcell_n
    rt.command(Cmd.INJECT_FAULT, fault)
    heater_cut = sto = gas_off = False
    t_fault = None
    for _ in range(300):                                   # 6 s 관찰
        rt.run_for(0.02)
        heater_cut |= rt.fw.hw_heater_cut
        sto |= rt.fw.sto_active
        gas_off |= not rt.fw.gas_power
        if t_fault is None and rt.seq.step == Step.FAULT:
            t_fault = rt.t_s
    st = rt.state()
    obs = {"fault_step": rt.seq.step.value, "alarms": sorted(_codes(rt)),
           "hmi_interlock": st.interlocks.get(il), "heater_cut": heater_cut, "sto": sto, "gas_off": gas_off,
           "force_end_n": round(rt.sensors.loadcell_n, 2), "dz_mm": round(rt.sensors.z_enc_mm - z0, 3)}
    hmi_ok = st.interlocks.get(il) == "TRIP" or alarm in _codes(rt)
    checks = {
        "FAULT 진입": rt.seq.step == Step.FAULT,
        f"알람 {alarm}": alarm in _codes(rt),
        "HMI 표시": hmi_ok,
        "히터 차단": heater_cut == exp["heater_cut"],
        "STO": sto == exp["sto"],
    }
    if "gas_off" in exp:
        checks["가스 차단"] = gas_off == exp["gas_off"]
    if exp.get("retract"):
        checks["후퇴 · 하중 해제"] = obs["dz_mm"] < -0.3 and obs["force_end_n"] < 1.0
    rec = _recover(rt)
    checks["복구 (확인→원인 제거→RESET)"] = rec is not None
    obs["recover_s"] = None if rec is None else round(rec, 1)
    return {"name": name, "fault": fault, "il": il, "alarm": alarm, "layer": exp["layer"],
            "observed": obs, "checks": checks, "pass": all(checks.values())}


def check_qtime(seed=0):
    rt = _runtime(seed)
    rt.command(Cmd.START)
    rt.until_step(Step.ALIGN, max_s=60)
    rt.command(Cmd.INJECT_FAULT, "qtime_delay")
    rt.run_for(0.1)
    first = rt.seq.step == Step.REDUCTION and "A007" in _codes(rt)
    rt.until_step(Step.ALIGN, max_s=60)
    rt.command(Cmd.INJECT_FAULT, "qtime_delay")
    rt.run_for(0.1)
    second = rt.seq.step == Step.FAULT and "A903" in _codes(rt)
    rec = _recover(rt)
    checks = {"1회차 A007 → 재환원": first, "2회차 A903 → FAULT": second, "복구": rec is not None}
    return {"name": "Q-time 초과", "fault": "qtime_delay", "il": "IL_QTIME", "alarm": "A007 / A903",
            "layer": "시퀀서", "observed": {"recover_s": None if rec is None else round(rec, 1)},
            "checks": checks, "pass": all(checks.values())}


def check_tool_hot(base):
    rt = copy.deepcopy(base)
    rt.command(Cmd.STOP)
    rt.until_step(Step.IDLE, max_s=150)
    hot = rt.sensors.tc_tool_c
    ok_hot, _ = rt.command(Cmd.TOOL_CHANGE)
    rt.run_until(lambda r: r.sensors.tc_tool_c < 55, max_s=300)
    ok_cold, _ = rt.command(Cmd.TOOL_CHANGE)
    checks = {f"고온({hot:.0f} °C) 교체 거부 · A009": (not ok_hot) and "A009" in _codes(rt),
              "60 °C 미만 교체 허용": ok_cold}
    return {"name": "툴 고온 잠금", "fault": "-", "il": "IL_TOOL_HOT", "alarm": "A009", "layer": "시퀀서",
            "observed": {"tool_c_at_stop": round(hot, 1)}, "checks": checks, "pass": all(checks.values())}


def base_at_bond(seed=0):
    rt = _runtime(seed)
    rt.command(Cmd.START)
    if not rt.run_until(lambda r: r.seq.step == Step.BOND and r.seq.hold_t is not None, 300):
        raise RuntimeError(f"본딩 유지까지 못 감: {rt.seq.step} {rt.seq.alarms.visible()}")
    rt.run_for(1.0)
    return rt


def run_all(seed=0):
    base = base_at_bond(seed)
    rows = [check_case(base, c) for c in CASES]
    rows.append(check_qtime(seed))
    rows.append(check_tool_hot(base))
    return rows


def main(out=None):
    t0 = time.time()
    rows = run_all()
    for r in rows:
        bad = [k for k, v in r["checks"].items() if not v]
        print(f"  {'일치' if r['pass'] else '불일치'}  {r['name']:<12} {r['layer']:<18} {r['alarm']:<10}"
              + (f"  복구 {r['observed'].get('recover_s')} s" if r['observed'].get('recover_s') is not None else "")
              + (f"  ✗ {bad}" if bad else ""))
    n = sum(r["pass"] for r in rows)
    print(f"시퀀서 연결 교차 확인 {n}/{len(rows)} 일치 · {time.time() - t0:.1f} s")
    if out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"rows": rows, "pass": n, "total": len(rows)}, f, ensure_ascii=False, indent=1, default=str)
    return rows


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
