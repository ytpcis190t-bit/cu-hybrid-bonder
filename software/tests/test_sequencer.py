"""공정 시퀀서 시험 — 작업 6·7·8번 (규약 4·6·8·9장).

SIL 장비(SilBackend: 고민수 펌웨어 + 통신 지연 5 ms + HW 인터록 회로 + 플랜트)로 전체 공정과 인터록을 확인한다.
시간을 줄이려고 본딩 직전 상태를 한 번 만들어 두고 테스트마다 복사해서 쓴다.
"""
import copy
import csv

import pytest

from software.control.aligner import PerfectAligner, SimAligner
from software.control.logger import ProcessLogger
from software.control.recipe import Cmd, Recipe
from software.control.runtime import ProcessRuntime
from software.control.sequencer import ProcessSequencer, Step
from software.firmware_sil.backend import SilBackend
from software.firmware_sil.signals import GasMode, Mode

FAST = dict(purge_time_s=2, reduce_time_s=10, bond_time_min=0.2)


def make_runtime(recipe=None, aligner=None, yield_fn=None, logger=None, seed=0):
    seq = ProcessSequencer(recipe or Recipe(name="test", **FAST), aligner=aligner or PerfectAligner(),
                           yield_fn=yield_fn, logger=logger)
    return ProcessRuntime(SilBackend(seed=seed), seq)


def codes(rt):
    return {a["code"] for a in rt.seq.alarms.visible()}


@pytest.fixture(scope="module")
def _at_bond_hold():
    rt = make_runtime()
    rt.command(Cmd.START)
    assert rt.run_until(lambda r: r.seq.step == Step.BOND and r.seq.hold_t is not None, 300)
    rt.run_for(1.0)
    return rt


@pytest.fixture
def at_bond(_at_bond_hold):
    return copy.deepcopy(_at_bond_hold)


@pytest.fixture(scope="module")
def _at_align():
    rt = make_runtime()
    rt.command(Cmd.START)
    assert rt.until_step(Step.ALIGN, max_s=60)
    return rt


@pytest.fixture
def at_align(_at_align):
    return copy.deepcopy(_at_align)


# ── 정상 공정 ───────────────────────────────────────────────
def test_full_process_with_vision_and_yield(tmp_path):
    logger = ProcessLogger(folder=tmp_path)
    rec = Recipe(name="full", **{**FAST, "bond_time_min": 0.5})
    rt = make_runtime(rec, aligner=SimAligner(seed=1),
                      yield_fn=lambda r: __import__("software.yield_sim", fromlist=["predict"])
                      .predict(r, n_wafers=20), logger=logger)
    ok, _ = rt.command(Cmd.START)
    assert ok
    assert rt.until_step(Step.DONE, Step.FAULT, max_s=300)
    assert rt.seq.step == Step.DONE, rt.seq.alarms.visible()

    events = [r["event"] for r in rt.seq.logger.rows]
    order = ["→REDUCTION", "→ALIGN", "→TACK", "접촉 감지", "→PUMPDOWN", "본딩 시작", "본딩 완료",
             "→COOL", "→UNLOAD", "→DONE"]
    idx = [next(i for i, e in enumerate(events) if key in e) for key in order]
    assert idx == sorted(idx)
    assert rt.seq.align_result["ok"]
    assert 0.0 <= rt.seq.yield_result["yield"] <= 1.0

    with open(logger.path, encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    assert rows[0][:3] == ["t_s", "step", "t_tool_c"]
    assert rows[-1][0] == "SUMMARY"
    assert len(rows) > 500                       # 100 ms 주기 기록


def test_bond_conditions(at_bond):
    """본딩 유지 중: 250 °C ± 2, 44 N ± 0.5, 진공 10⁻³ Torr 이하."""
    rt = at_bond
    for _ in range(20):
        rt.run_for(0.25)
        s = rt.sensors
        assert abs(s.tc_tool_c - 250) < 2.0
        assert abs(s.loadcell_n - 44) < 0.5
        assert s.p_chamber_torr <= 1e-3


# ── 인터록 (규약 8장 · 회로도 WIR_02) ──────────────────────
@pytest.mark.parametrize("fault,code", [("door_open", "A002"), ("estop", "A001"), ("overload", "A005")])
def test_sr1_stop_group(at_bond, fault, code):
    """SR1 정지군 (비상정지 · 도어 · 과하중 HW 90 N): 히터 · STO · 가스 차단, Z 는 그 자리에 정지."""
    rt = at_bond
    rt.command(Cmd.INJECT_FAULT, fault)
    rt.run_for(0.2)
    assert rt.seq.step == Step.FAULT and code in codes(rt)
    assert rt.fw.hw_heater_cut and rt.fw.sto_active and not rt.fw.gas_power
    z0 = rt.sensors.z_enc_mm
    rt.run_for(1.0)
    assert abs(rt.sensors.z_enc_mm - z0) < 0.01


@pytest.mark.parametrize("fault,code", [("coolant_low", "A004"), ("h2_leak", "A006")])
def test_sr2_heat_group(at_bond, fault, code):
    """SR2 가열 차단군 (냉각수 · H₂): 히터만 차단, STO 없음 (H₂ 는 가스도 차단)."""
    rt = at_bond
    rt.command(Cmd.INJECT_FAULT, fault)
    rt.run_for(0.2)
    assert rt.seq.step == Step.FAULT and code in codes(rt)
    assert rt.fw.hw_heater_cut and not rt.fw.sto_active
    assert rt.fw.gas_power == (fault != "h2_leak")


@pytest.mark.parametrize("fault,code", [("overload_sw", "A005"), ("cam_in", "A008"), ("tc_drift", "A003")])
def test_sw_guards_retract(at_bond, fault, code):
    """펌웨어 감시 (과하중 SW 55 N · 카메라 · 열전대 불일치): 안전 릴레이는 그대로, 0.5 mm 후퇴로 하중 해제."""
    rt = at_bond
    rt.command(Cmd.INJECT_FAULT, fault)
    rt.run_for(1.5)
    assert rt.seq.step == Step.FAULT and code in codes(rt)
    assert rt.sensors.sr_stop_ok and not rt.fw.sto_active
    assert rt.sensors.loadcell_n < 1.0


def test_heater_short_three_layer_protection(at_bond):
    """히터 MOSFET 단락: 펌웨어 히터 감시(A010) → SW 정지 요청 → SR1 이 전원 차단. 툴이 350 °C 를 넘지 않는다."""
    rt = at_bond
    rt.command(Cmd.INJECT_FAULT, "heater_short")
    peak, cut = 0.0, False
    for _ in range(300):
        rt.run_for(0.05)
        peak = max(peak, rt.backend.plant.head.t_tool_c)
        cut |= rt.fw.hw_heater_cut
    assert "A010" in codes(rt) and rt.seq.step == Step.FAULT
    assert cut and peak < 350.0
    assert rt.backend.plant.head.t_tool_c < peak - 20          # 차단 후 식고 있음


def test_reset_requires_ack_and_cleared_cause(at_bond):
    rt = at_bond
    rt.command(Cmd.INJECT_FAULT, "door_open")
    rt.run_for(0.2)
    ok, msg = rt.command(Cmd.RESET)
    assert not ok and "A002" in msg                           # 확인 전
    rt.command(Cmd.ACK_ALARM)
    ok, _ = rt.command(Cmd.RESET)
    assert not ok                                             # 도어 아직 열림 (HW 입력)
    ok, _ = rt.command(Cmd.CLEAR_FAULTS)                      # 도어 닫음
    assert ok
    rt.run_for(0.1)
    ok, _ = rt.command(Cmd.RESET)
    assert ok and rt.seq.step == Step.IDLE
    rt.run_for(0.1)
    assert rt.sensors.safety_relay_ok and not rt.fw.sto_active  # 안전 릴레이 재투입


@pytest.mark.parametrize("fault,code", [("heater_short", "A010"), ("overload_sw", "A005")])
@pytest.mark.parametrize("gap_s", [1.0, 2.4])
def test_fw_latched_alarm_needs_single_ack(at_bond, fault, code, gap_s):
    """펌웨어 래치 알람: HMI 순서(알람 확인 1회 → 고장 원인 제거 → RESET)로 한 번에 복구하고,
    RESET 직후 통신 지연 동안 남은 옛 상태 때문에 같은 알람이 다시 올라오지 않아야 한다 (v1.0-rc2 · rc3)."""
    rt = at_bond
    rt.command(Cmd.INJECT_FAULT, fault)
    rt.run_for(6.0)
    assert code in codes(rt)
    rt.command(Cmd.ACK_ALARM)
    rt.run_for(gap_s)                                         # 확인 뒤 같은 알람이 다시 쌓이면 안 됨
    assert [a["code"] for a in rt.seq.alarms.visible()].count(code) == 1
    rt.command(Cmd.CLEAR_FAULTS)
    rt.run_for(gap_s)
    ok, msg = rt.command(Cmd.RESET)
    assert ok, msg
    rt.run_for(2.0)
    assert rt.seq.step == Step.IDLE, [a["code"] for a in rt.seq.alarms.visible()]
    assert not rt.seq.alarms.visible() and rt.sensors.safety_relay_ok


def test_qtime_exceeded_requalifies_then_faults(at_align):
    rt = at_align
    rt.command(Cmd.INJECT_FAULT, "qtime_delay")
    rt.run_for(0.1)
    assert rt.seq.step == Step.REDUCTION and "A007" in codes(rt)
    assert rt.until_step(Step.ALIGN, max_s=60)    # 재환원 후 다시 정렬
    rt.command(Cmd.INJECT_FAULT, "qtime_delay")
    rt.run_for(0.1)
    assert rt.seq.step == Step.FAULT and "A903" in codes(rt)


def test_tack_has_no_overshoot(at_align):
    """시퀀서 접촉 탐색(0.3 N) → 펌웨어 하중 제어 인계: 5 N 가접합이 튀지 않는다 (수정 전 6.5 N)."""
    rt = at_align
    peak = 0.0
    while rt.seq.step != Step.PUMPDOWN and rt.t_s < 120:
        rt.run_for(0.01)
        if rt.seq.step == Step.TACK:
            peak = max(peak, rt.backend.plant.axis.force_n)
    assert rt.seq.step == Step.PUMPDOWN
    assert peak < 5.5


# ── 명령 (규약 4.2) ────────────────────────────────────────
def test_stop_during_bond_cools_and_returns_idle(at_bond):
    rt = at_bond
    ok, _ = rt.command(Cmd.STOP)
    assert ok and rt.seq.step == Step.COOL
    assert rt.until_step(Step.IDLE, max_s=120)
    assert rt.sensors.tc_tool_c <= 101 and rt.sensors.z_enc_mm < 1.5


def test_pause_only_where_allowed(at_bond, at_align):
    ok, _ = at_bond.command(Cmd.PAUSE)
    assert not ok and "A102" in codes(at_bond)
    ok, _ = at_align.command(Cmd.PAUSE)
    assert ok
    n = at_align.seq.align_attempts
    at_align.run_for(2.0)
    assert at_align.seq.align_attempts == n     # 정지 중에는 측정 안 함
    at_align.command(Cmd.RESUME)
    assert at_align.until_step(Step.TACK, max_s=10)


def test_invalid_recipe_rejected():
    rt = make_runtime()
    ok, msg = rt.command(Cmd.LOAD_RECIPE, {"bond_force_n": 80})
    assert not ok and "A101" in codes(rt)
    assert rt.seq.recipe.bond_force_n == 44.0
    ok, _ = rt.command(Cmd.LOAD_RECIPE, {"name": "ok", "bond_force_n": 40, **FAST})
    assert ok and rt.seq.recipe.bond_force_n == 40


def test_tool_change_locked_when_hot(at_bond):
    rt = at_bond
    rt.command(Cmd.STOP)
    rt.until_step(Step.IDLE, max_s=120)
    ok, _ = rt.command(Cmd.TOOL_CHANGE)          # 약 100 °C → 잠금
    assert not ok and "A009" in codes(rt)
    rt.run_until(lambda r: r.sensors.tc_tool_c < 55, max_s=200)
    ok, _ = rt.command(Cmd.TOOL_CHANGE)
    assert ok


def test_start_rejected_while_running(at_bond):
    ok, _ = at_bond.command(Cmd.START)
    assert not ok


def test_hmi_recovery_after_heater_short_stays_idle():
    """HMI 경로(SimController, 60× 빨리감기 → 1×)에서 히터 단락 복구 후 RESET 직후 A010 이 다시 뜨지 않아야 한다 (v1.0-rc3).

    rc2 까지는 RESET 때 펌웨어 알람 기억을 비워서, 통신 지연 동안 남은 옛 상태의 A010 이 다시 올라와 FAULT 로 돌아갔다.
    """
    from software.hmi.controller import SimController
    rt = make_runtime(recipe=Recipe(name="test"))
    c = SimController(rt)
    c.submit(Cmd.SET_SIM_SPEED, 60)
    c.submit(Cmd.START)
    for _ in range(900):
        c.advance(0.1)
        if rt.seq.step == Step.BOND and rt.seq.hold_t is not None:
            break
    assert rt.seq.step == Step.BOND

    def adv(sec):
        for _ in range(int(sec * 10)):
            c.advance(0.1)
    c.submit(Cmd.SET_SIM_SPEED, 1)
    adv(1.5)
    c.submit(Cmd.INJECT_FAULT, "heater_short")
    adv(6.6)
    assert "A010" in codes(rt)
    c.submit(Cmd.ACK_ALARM)
    adv(2.4)
    c.submit(Cmd.CLEAR_FAULTS)
    adv(2.4)
    c.submit(Cmd.RESET)
    adv(2.0)
    assert c.results[-1][2], c.results[-1]
    assert rt.seq.step == Step.IDLE and not rt.seq.alarms.visible()
