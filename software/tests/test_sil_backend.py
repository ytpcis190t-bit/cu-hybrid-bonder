"""SIL 장비 완료 기준 시험 (docs/sil_firmware_guide.md 4장, 작업 13–15).

SilBackend = 고민수 펌웨어 + 통신 지연 + HW 인터록 회로 + 플랜트. 시퀀서와 연결해 확인한다.
"""
import pytest

backend_mod = pytest.importorskip("software.firmware_sil.backend",
                                  reason="SilBackend 아직 없음 (작업 13·14번)")

from software.control.aligner import PerfectAligner  # noqa: E402
from software.control.recipe import Cmd, Recipe  # noqa: E402
from software.control.runtime import ProcessRuntime  # noqa: E402
from software.control.sequencer import ProcessSequencer, Step  # noqa: E402
from software.firmware_sil.signals import Mode, Setpoint  # noqa: E402

FAST = dict(purge_time_s=2, reduce_time_s=10, bond_time_min=0.2)


def make_backend():
    return backend_mod.SilBackend(seed=0)


def test_holds_fixed_setpoint_without_sequencer():
    be = make_backend()
    # 1) 접촉까지 내려가기
    sp = Setpoint(mode=Mode.POSITION, z_set_mm=59.9, t_set_c=250.0)
    for _ in range(8000):
        s, _ = be.step(0.001, sp)
    z = s.z_enc_mm
    while s.loadcell_n < 0.3 and z < 60.5:
        z += 0.00002
        for _ in range(1):
            s, _ = be.step(0.001, Setpoint(mode=Mode.POSITION, z_set_mm=z, t_set_c=250.0))
    # 2) 하중 제어
    sp = Setpoint(mode=Mode.FORCE_CTRL, force_set_n=44.0, t_set_c=250.0)
    for _ in range(20000):
        s, fw = be.step(0.001, sp)
    assert abs(s.tc_tool_c - 250.0) < 2.0
    assert abs(s.loadcell_n - 44.0) < 0.5
    assert not fw.loop_overrun


def make_runtime():
    seq = ProcessSequencer(Recipe(name="sil", **FAST), aligner=PerfectAligner())
    return ProcessRuntime(make_backend(), seq)


def test_full_process_reaches_done():
    rt = make_runtime()
    rt.command(Cmd.START)
    assert rt.until_step(Step.DONE, Step.FAULT, max_s=400)
    assert rt.seq.step == Step.DONE, rt.seq.alarms.visible()


@pytest.fixture
def at_bond():
    rt = make_runtime()
    rt.command(Cmd.START)
    assert rt.run_until(lambda r: r.seq.step == Step.BOND and r.seq.hold_t is not None, 300)
    return rt


@pytest.mark.parametrize("fault", ["door_open", "estop", "overload"])
def test_sr1_interlocks(at_bond, fault):
    at_bond.command(Cmd.INJECT_FAULT, fault)
    at_bond.run_for(0.2)
    assert at_bond.seq.step == Step.FAULT
    assert at_bond.fw.hw_heater_cut and at_bond.fw.sto_active


@pytest.mark.parametrize("fault", ["coolant_low", "h2_leak"])
def test_sr2_interlocks(at_bond, fault):
    at_bond.command(Cmd.INJECT_FAULT, fault)
    at_bond.run_for(0.2)
    assert at_bond.seq.step == Step.FAULT
    assert at_bond.fw.hw_heater_cut and not at_bond.fw.sto_active


@pytest.mark.parametrize("fault", ["overload_sw", "cam_in"])
def test_sw_interlocks_retract(at_bond, fault):
    at_bond.command(Cmd.INJECT_FAULT, fault)
    at_bond.run_for(1.2)
    assert at_bond.seq.step == Step.FAULT
    assert at_bond.sensors.loadcell_n < 1.0
