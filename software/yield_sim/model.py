"""Cu–Cu 직접 접합 면적률 모델 (Liu et al., Sci. Rep. 2015 기반).

중간고사 midterm/yield_simulation_code/model.py 를 모듈화한 것. 계산식과 상수는 그대로이고,
이름·단위·설명만 정리했다. 모든 함수는 numpy 배열을 그대로 받아 다이별 계산에 쓸 수 있다.

계산 흐름
    표면 확산계수 Ds(T, f111)  →  공극을 메우는 데 필요한 시간 t_req(Rq, f111, T)
    →  접합 면적률 A = 1 - exp(-K · t / t_req)
"""
import numpy as np

# ── 물리 상수 ──────────────────────────────────────────────
K_B_EV = 8.617e-5            # 볼츠만 상수 [eV/K]
T_REF_K = 473.15             # 기준 온도 200 °C [K]
CU_LATTICE_NM = 0.3615       # Cu 격자 상수 [nm]
D111_NM = CU_LATTICE_NM / np.sqrt(3)   # (111) 면간 거리 [nm]

# ── 모델 파라미터 (중간고사 보정값) ─────────────────────────
EA_EV = 0.338                # (111) 표면 확산 활성화 에너지 [eV]
D111_REF_CM2_S = 1e-7        # 200 °C 에서 (111) 표면 확산계수 [cm²/s]
K_FIT = 1.759                # 면적률 식의 보정 계수 (200 °C, 60 min 보정)
R_CM = 1e-4                  # 공극 특성 반경 1 µm [cm]
M_PER_RQ = 6.9               # 거칠기 → 메워야 할 원자층 수 환산 계수
KTS_COEF = 670.0             # kT/γΩ 항 계수

# Liu Table 1: (100)/(111) 확산계수 비 [cm²/s]
_LIU_T_K = np.array([150, 200, 250, 300]) + 273.15
_LIU_D111 = np.array([6.85e-6, 9.42e-6, 1.22e-5, 1.51e-5])
_LIU_D100 = np.array([2.15e-10, 1.19e-9, 4.74e-9, 1.48e-8])


def ratio_100_to_111(t_k):
    """(100)/(111) 표면 확산계수 비. Liu Table 1 을 로그 보간."""
    return np.exp(np.interp(t_k, _LIU_T_K, np.log(_LIU_D100 / _LIU_D111)))


def surface_diffusivity(t_k, f111):
    """혼합 배향 Cu 의 유효 표면 확산계수 [cm²/s].

    t_k  : 온도 [K]
    f111 : (111) 배향 비율 0–1
    """
    d111 = D111_REF_CM2_S * np.exp(-EA_EV / K_B_EV * (1 / t_k - 1 / T_REF_K))
    return f111 * d111 + (1 - f111) * d111 * ratio_100_to_111(t_k)


def required_time_s(rq_nm, f111, temp_c):
    """접합 계면의 공극을 메우는 데 필요한 특성 시간 [s]."""
    t_k = temp_c + 273.15
    layers = M_PER_RQ * rq_nm / D111_NM
    kts = KTS_COEF * t_k / T_REF_K
    return layers * kts * R_CM ** 2 / (2 * surface_diffusivity(t_k, f111))


def area_ratio(rq_nm, f111, temp_c, time_min):
    """접합 면적률 0–1.

    rq_nm    : 표면 거칠기 Rq [nm]
    f111     : (111) 배향 비율 0–1
    temp_c   : 접합 계면 온도 [°C]
    time_min : 접합 유지 시간 [min]

    참고: 이 모델은 하중을 변수로 쓰지 않는다 (Liu 조건 0.69 MPa 고정을 가정).
    """
    return 1 - np.exp(-K_FIT * time_min * 60 / required_time_s(rq_nm, f111, temp_c))
