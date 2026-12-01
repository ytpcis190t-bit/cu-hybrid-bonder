"""Rev.B 안전 회로 검증 시뮬레이션.

1) 과열 폭주 (AlN 구동 MOSFET 단락 고장) — 보호 계층별 최고 온도
   열 모델은 중간 제출본 18쪽의 2-노드 모델 값을 쓴다:
   AlN 9 J/K, WC 툴+다이 6 J/K, MACOR 0.088 W/K, 복사 ε 0.5, 1 kW → 400 °C 6.5 s.
   히터–툴 접촉 전도도 G_ht 는 "1 kW 로 400 °C 까지 6.5 s"를 맞추도록 역산한다.
2) 비상정지 타이밍 (디지털 타이밍도)
3) 인터록 로직 고장 주입 시험 (안전 릴레이 2채널 + 수동 리셋 + 피드백 감시)

부품 응답 시간은 일반적인 카탈로그 범위의 가정값이다 (그림에 표기).
"""
import json, os, sys
import numpy as np
from scipy.optimize import brentq
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

OUT = os.path.dirname(os.path.abspath(__file__))
SIG = 5.67e-8

C_H, C_T, G_M, EPS = 9.0, 6.0, 0.088, 0.5
A_RAD = 0.0026          # m², 히터·툴 노출 면적 (30×30 양면 + 측면 근사)
P_MAX = 1000.0
T_SET = 250.0           # 접합 레시피 (툴)
T_LIMIT = 430.0         # 하드와이어 과열 차단
TAU_TC = 0.3            # 열전대 지연 (24쪽과 같은 값)
TAU_BIMETAL = 6.0       # 스냅 디스크 서모스탯 (가정)
from hw_interlock import T_SR, T_K, T_STO, T_LIMITER  # noqa: E402  (응답 시간 가정값은 한 곳에서)


def step(Th, Tt, P, dt, Ght):
    rad_h = EPS * SIG * A_RAD * 0.5 * ((Th + 273.15) ** 4 - 298.15 ** 4)
    rad_t = EPS * SIG * A_RAD * 0.5 * ((Tt + 273.15) ** 4 - 298.15 ** 4)
    dTh = (P - G_M * (Th - 25) - Ght * (Th - Tt) - rad_h) / C_H
    dTt = (Ght * (Th - Tt) - rad_t) / C_T
    return Th + dTh * dt, Tt + dTt * dt


def heatup_time(Ght, target=400.0, dt=1e-3):
    Th = Tt = 25.0
    for i in range(int(30 / dt)):
        Th, Tt = step(Th, Tt, P_MAX, dt, Ght)
        if Tt >= target:
            return i * dt
    return 99.0


G_HT = brentq(lambda g: heatup_time(g) - 6.5, 1.0, 200.0)


def runaway(layers, t_fault=10.0, T_end=40.0, dt=1e-3):
    """layers: 'sw' (제어기 감시), 'limiter' (열전대 한계 제어기), 'bimetal'"""
    Th = Tt = 25.0
    Tm_tc1 = Tm_tc2 = Tm_bi = 25.0
    I = 0.0
    trip_at, cut, cause = None, False, None
    out = []
    for i in range(int(T_end / dt)):
        t = i * dt
        # 정상 제어 (툴 250 °C, PI + 피드포워드) — 10 ms 주기
        if i % 10 == 0:
            e = T_SET - Tm_tc1
            I = np.clip(I + 4.0 * e * 0.01, -200, 400)
            u = np.clip(12.0 * e + I + 0.088 * (T_SET - 25) + 8.0, 0, P_MAX)
        P = u
        if t >= t_fault:
            P = P_MAX                       # MOSFET 단락: 명령과 무관하게 최대 출력
        if cut:
            P = 0.0
        Th, Tt = step(Th, Tt, P, dt, G_HT)
        Tm_tc1 += (Th - Tm_tc1) * dt / TAU_TC
        Tm_tc2 += (Th - Tm_tc2) * dt / TAU_TC
        Tm_bi += (Th - Tm_bi) * dt / TAU_BIMETAL
        if trip_at is None:
            if "sw" in layers and t >= t_fault and Tm_tc1 > T_SET + 30 and i % 10 == 0:
                trip_at, cause = t + 0.010 + T_K, "제어기 감시 (명령 0 · 온도 +30 K)"
            elif "limiter" in layers and Tm_tc2 >= T_LIMIT:
                trip_at, cause = t + T_LIMITER + T_SR + T_K, "열전대 한계 제어기 430 °C"
            elif "bimetal" in layers and Tm_bi >= T_LIMIT:
                trip_at, cause = t + T_SR + T_K, "바이메탈 서모스탯 430 °C"
        if trip_at is not None and t >= trip_at:
            cut = True
        if i % 20 == 0:
            out.append((t, Th, Tt))
    a = np.array(out)
    return dict(t=a[:, 0].tolist(), Th=a[:, 1].tolist(), Tt=a[:, 2].tolist(),
                peak_h=float(a[:, 1].max()), peak_t=float(a[:, 2].max()),
                trip=None if trip_at is None else float(trip_at), cause=cause)


# ------------------------------------------------------------------ 인터록 로직
# 회로 논리는 hw_interlock.py (규약 8장 IL_ 이름 · SR1 정지군 / SR2 가열 차단군), 시험은 test_hw_interlock.py
import inspect  # noqa: E402
import test_hw_interlock as TH  # noqa: E402

CASES = {
    "test_normal_powered": "정상 입력 + 리셋 → 출력 ON",
    "test_no_output_before_reset": "전원 투입 직후 리셋 전 → 출력 OFF",
    "test_estop": "IL_ESTOP 비상정지 → 히터 · 가스 · STO",
    "test_door": "IL_DOOR 도어 열림 → 히터 · STO",
    "test_overload_hw_only_above_90n": "IL_OVERLOAD 55 N은 SW 몫 · 90 N 초과에서 HW 트립",
    "test_sw_stop_request_drives_sto": "SW 정지 요청 → SR1 경유 STO",
    "test_overtemp_keeps_z": "IL_OVERTEMP 430 °C → 히터만 차단, Z 유지",
    "test_overtemp_bimetal_alone": "IL_OVERTEMP 바이메탈 단독 동작",
    "test_coolant": "IL_COOLANT 1 L/min 미만 → 히터만 차단",
    "test_h2_leak_closes_gas": "IL_H2_LEAK → 히터 차단 + 가스 밸브 닫힘",
    "test_no_auto_restart": "원인 해소만 → 자동 재기동 금지",
    "test_reset_rejected_while_cause_present": "원인 남은 채 리셋 → 거부",
    "test_reset_after_cause_cleared": "원인 해소 후 리셋 → 복구",
    "test_single_channel_open_trips_and_blocks_reset": "한 채널만 개방(단선) → 트립 · 리셋 거부",
    "test_contactor_weld_blocks_reset": "K1 용착 상태 리셋 → 거부",
    "test_weld_single_fault_still_cuts_heater": "K1 용착 중 비상정지 → K2가 차단",
    "test_estop_timing": "비상정지 → STO ≤ 26 ms · 히터 ≤ 37 ms",
}


def logic_tests():
    rows = []
    fns = sorted(((n, f) for n, f in inspect.getmembers(TH, inspect.isfunction) if n.startswith("test_")),
                 key=lambda x: x[1].__code__.co_firstlineno)
    for n, f in fns:
        try:
            f(); ok = True
        except AssertionError:
            ok = False
        rows.append(dict(case=CASES.get(n, n), pass_=ok))
    return rows


def estop_timeline():
    """비상정지 시점 0 ms 기준 사건 (가정 응답 시간)"""
    ev = [("비상정지 입력", 0), ("안전 릴레이 출력 OFF", T_SR * 1e3), ("서보 STO (토크 차단)", (T_SR + T_STO) * 1e3),
          ("K1 · K2 개방 (히터 전원 이중 차단)", (T_SR + T_K) * 1e3),
          ("신호등 적색 · 부저", T_SR * 1e3 + 10)]
    return ev


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    print(f"G_ht = {G_HT:.2f} W/K  (1 kW → 400 °C {heatup_time(G_HT):.2f} s)")
    res = {"G_ht": G_HT}
    for name, layers in [("bimetal", ("bimetal",)), ("limiter", ("limiter", "bimetal")),
                         ("all", ("sw", "limiter", "bimetal"))]:
        r = runaway(layers)
        res[name] = r
        print(name, f"peak heater {r['peak_h']:.0f} °C, tool {r['peak_t']:.0f} °C, trip {r['trip']}", r["cause"])
    res["tests"] = logic_tests()
    for row in res["tests"]:
        print(row)
    res["estop"] = estop_timeline()
    json.dump(res, open(os.path.join(OUT, "safety.json"), "w"), ensure_ascii=False)
