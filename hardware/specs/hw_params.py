"""HW 사양 · 센서/구동부 모델 파라미터 (인터페이스 규약 7.3 · 8장의 HW 값).

디지털 트윈 플랜트 · SIL 펌웨어 · HW 인터록 모듈이 같은 값을 쓰도록 한 곳에 둔다.
basis: 근거 — '설계'(도면 · 계산), '중간'(중간 발표 쪽), '가정'(카탈로그 범위의 팀 가정, 실측 없음)
실행하면 hw_params.json 을 다시 쓴다.
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))

# ---- 진공 챔버 · 배기 (PUMPDOWN)
CH_INNER_MM = (300, 300, 117)                      # 설계: revb.py 진공 챔버 내부
V_CHAMBER_L = CH_INNER_MM[0] * CH_INNER_MM[1] * CH_INNER_MM[2] * 1e-6
V_BELLOWS_L = math.pi * (74 / 2) ** 2 * 98 * 1e-6  # 설계: 벨로즈 ID 74 · 자유장 98
V_LINE_L = 0.3                                     # 가정: KF40 배관 · 밸브
V_TOTAL_L = V_CHAMBER_L + V_BELLOWS_L + V_LINE_L
S_EFF_LPS = 1.2        # 가정: 2단 로터리 5 m³/h(1.39 L/s), KF40 1 m 배관 손실 후 유효 속도
P_ULT_TORR = 5e-4      # 가정: 2단 로터리 도달 압력 (가스 밸러스트 닫음)
P_ATM_TORR = 760.0
TAU_PUMP_S = V_TOTAL_L / S_EFF_LPS


def pumpdown_p(t_s):
    """챔버 압력 [Torr] — 1차 배기 모델 (탈기체 무시)"""
    return P_ULT_TORR + (P_ATM_TORR - P_ULT_TORR) * math.exp(-t_s / TAU_PUMP_S)


def pumpdown_time(p_target):
    return TAU_PUMP_S * math.log((P_ATM_TORR - P_ULT_TORR) / (p_target - P_ULT_TORR))


T_PUMP_1E3_S = pumpdown_time(1e-3)

PARAMS = {
    "version": "0.2",
    "sensors": {
        "loadcell_n": {"fs_n": 100, "bits": 24, "sps": 4000, "noise_sigma_n": 0.03,
                       "basis": "설계 BOM 14 (100 N FS · 24-bit) · 잡음은 중간 24쪽 하중 루프 모델 값"},
        "tc_tool_c": {"tau_s": 0.3, "redundant": "tc_tool2_c (TC2: 한계 제어기 입력과 공용)",
                      "diff_alarm_c": 15, "basis": "중간 24쪽 열전대 지연 · 2중 열전대 차이 15 °C는 K형 허용차(±2.2 °C 또는 0.75 %) 대비 충분한 여유"},
        "tc_chuck_c": {"tau_s": 0.3, "basis": "중간 24쪽"},
        "z_enc_mm": {"stroke_mm": 65, "origin": "상한 0 · 하강 +", "resolution_um": 0.1,
                     "basis": "설계: 볼스크루 Ø12 C5 · 서보 23-bit 엔코더(가정: 리드 2 mm → 0.24 nm/count) — 유효 분해능은 C5 리드 오차 · 백래시를 고려해 0.1 µm로 둠"},
        "p_chamber_torr": {"model": "P(t) = P_ult + (760 − P_ult)·exp(−t/τ)", "tau_s": round(TAU_PUMP_S, 2),
                           "p_ult_torr": P_ULT_TORR, "v_total_l": round(V_TOTAL_L, 2), "s_eff_lps": S_EFF_LPS,
                           "t_to_1e-3_s": round(T_PUMP_1E3_S, 1), "pumpdown_timeout_s": 300,
                           "basis": "설계: 챔버 내부 300×300×117 + 벨로즈 · 배관 / 가정: 2단 로터리 5 m³/h, 탈기체 무시 → 실제는 더 느릴 수 있어 시간 초과를 2배 이상(300 s)으로"},
        "coolant_lpm": {"nominal_lpm": 2.0, "trip_lpm": 1.0, "jacket_heat_w": 198,
                        "basis": "중간 CAD_04 주기: 재킷 제거 열 198 W, 1 L/min에서 냉각수 상승 2.8 K → 정격 2 L/min, 유량 스위치 1 L/min (CAD_06 S8과 같음)"},
        "door1_closed": {"type": "bool", "basis": "로드락 문 · 안전 스위치 NC (2채널)"},
        "door2_closed": {"type": "bool", "basis": "챔버 뚜껑 · 안전 스위치 NC (2채널)"},
        "estop_ok": {"type": "bool", "basis": "비상정지 2개 · 2채널 직렬"},
        "cam_inserted": {"type": "bool", "basis": "카메라 슬라이드 격납 센서 (기말 신규)"},
        "h2_leak_ok": {"type": "bool", "basis": "H₂ 가스 감지기 릴레이 접점 (중간 BOM 가스 감지기)"},
        "sr_stop_ok": {"type": "bool", "basis": "안전 릴레이 기능 그룹 SR1(정지군) 상태 읽기 — HW 신규 제안"},
        "sr_heat_ok": {"type": "bool", "basis": "안전 릴레이 기능 그룹 SR2(가열 차단군) 상태 읽기 — HW 신규 제안"},
        "k_feedback_ok": {"type": "bool", "basis": "K1 · K2 보조 b접점 (용착 감시) — HW 신규 제안"},
        "sto_state": {"type": "bool", "basis": "서보 STO 상태 읽기 — HW 신규 제안"},
    },
    "actuators": {
        "heater_duty": {"max_w": 1000, "supply_v": 48, "pwm_period_s": 0.01, "heatup_400c_s": 6.5,
                        "basis": "중간 18쪽 2-노드 모델 (AlN 9 J/K, 툴+다이 6 J/K, MACOR 0.088 W/K)"},
        "z_vel_cmd_mm_s": {"servo_lag_s": 0.005, "comm_delay_max_s": 0.008,
                           "basis": "서보 1차 지연 5 ms (중간 24쪽) · 통신 지연 운용 한계 8 ms (하중 루프 재현, simulation/analysis)"},
        "sto_active": {"note": "SW는 STO를 '요청'만 한다 (SR1 입력에 직렬인 SW 정지 릴레이). 실제 STO는 안전 릴레이 SR1이 구동"},
        "gas_valve": {"note": "N₂/H₂ 밸브는 NC 솔레노이드 · 전원은 안전 릴레이 반도체 출력 Q3 → SR1 트립 또는 H₂ 누설 시 전원 차단으로 닫힘"},
    },
    "interlock_hw": {
        "IL_ESTOP": {"group": "SR1", "input": "ES1 · ES2 (2채널 NC)"},
        "IL_DOOR": {"group": "SR1", "input": "DOOR1 · DOOR2 (2채널 NC)"},
        "IL_OVERLOAD": {"group": "SR1", "hw_trip_n": 90, "sw_trip_n": 55,
                        "basis": "SW 55 N: KPI 50 N + 여유 → 정지 후 0.5 mm 후퇴 / HW 90 N: 로드셀 100 N FS 보호 · 다이 1.4 MPa — SW가 못 막았을 때의 마지막 단"},
        "IL_OVERTEMP": {"group": "SR2", "hw_trip_c": 430, "sw_trip_c": 410,
                        "basis": "HW: TC2 열전대식 한계 제어기 + 바이메탈 서모스탯 430 °C / SW 410 °C · 2중 열전대 차이 15 °C"},
        "IL_COOLANT": {"group": "SR2", "hw_trip_lpm": 1.0},
        "IL_H2_LEAK": {"group": "SR2", "also": "Q3 차단 → 가스 밸브 닫힘"},
    },
    "groups": {
        "SR1": {"name": "정지군", "action": "K1 · K2 개방(히터 차단) + STO(Z 토크 차단, SBC 브레이크) + Q3 차단(가스 밸브 닫힘)"},
        "SR2": {"name": "가열 차단군", "action": "K1 · K2 개방(히터 차단). Z 서보는 살아 있어 SW가 후퇴 · 냉각을 계속할 수 있음"},
    },
    "sequence": {
        "z_cam_safe_mm": 15.0,
        "z_cam_safe_basis": "IF_02 스윕: 하강 17.5 mm에서 다이–카메라 틈 5 mm(최소 틈) → 2.5 mm 여유를 두고 15 mm. 카메라 삽입 중 z_mm > 15 이면 하강 금지",
        "purge_s": 30, "purge_basis": "가정: 로드락 약 1 L, N₂ 10 L/min → 체적 3회 교환 18 s + 여유",
        "reduce_time_s": 120, "reduce_basis": "가정 유지 (HW로 확정할 수 없음 — 문헌 확인 필요)",
    },
}

if __name__ == "__main__":
    json.dump(PARAMS, open(os.path.join(HERE, "hw_params.json"), "w"), ensure_ascii=False, indent=1)
    print(f"V {V_TOTAL_L:.2f} L · tau {TAU_PUMP_S:.2f} s · 1e-3 Torr at {T_PUMP_1E3_S:.0f} s")
