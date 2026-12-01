"""작업 15번 확장 시험 — 시퀀서 + SIL 장비 연결 상태 교차 확인 11종 + 복구 절차.

고민수 교차 확인(test_firmware_sil.py, 시간표 9종)과 별개로, 실제 공정 흐름에서 같은 결과가 나오는지 본다.
"""
import pytest

from simulation.sil import sequencer_check as X


@pytest.fixture(scope="module")
def rows():
    return {r["name"]: r for r in X.run_all()}


def test_all_eleven_interlocks_match_and_recover(rows):
    assert len(rows) == 11
    bad = {n: [k for k, v in r["checks"].items() if not v] for n, r in rows.items() if not r["pass"]}
    assert not bad, bad


@pytest.mark.parametrize("name,heater,sto", [
    ("비상정지", True, True), ("과하중 104 N", True, True), ("냉각수 부족", True, False),
    ("과하중 58 N", False, False), ("히터 MOSFET 단락", True, True),
])
def test_layer_behaviour(rows, name, heater, sto):
    o = rows[name]["observed"]
    assert o["heater_cut"] == heater and o["sto"] == sto
