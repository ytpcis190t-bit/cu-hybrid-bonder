"""하드와이어 인터록 모델 — 인터페이스 규약 8장의 HW 인터록을 SIL 루프에 끼워 넣는 모듈.

실물 안전 회로(WIR_02)를 그대로 옮긴 논리 모델이다. SW 시퀀서와 별개로 동작하며,
SW는 status 의 신호를 읽어 알람 · 로그만 남긴다 (규약 8장).

    hw = HwInterlock()
    sensors = plant.step(dt_s=0.001, act=act)                 # 규약 7.2
    act = firmware.tick(sensors, setpoint)
    act, hw_status = hw.tick(sensors, act, reset=cmd_reset)   # ← HW 안전 회로가 구동 출력을 막는다

구성 (WIR_02)
  SR1 정지군      IL_ESTOP · IL_DOOR · IL_OVERLOAD(90 N) + SW 정지 요청 → K1 · K2 · Q3 개방 + STO
  SR2 가열 차단군  IL_OVERTEMP(430 °C) · IL_COOLANT(1 L/min) · IL_H2_LEAK      → K1 · K2 개방 (H₂ 누설은 Q3도)
  K1 · K2 직렬 = 히터 전원(AlN · 척 SSR) 이중 차단, Q3 = 가스 밸브(NC) 전원 (안전 릴레이 반도체 출력)
  SR1 · SR2 는 설정형 안전 릴레이 한 대의 두 기능 그룹 (제어반 BOM 31)
  안전 릴레이: 2채널 입력 · 수동 리셋(하강 에지) · 자동 재기동 금지 · K 보조 b접점 피드백 · 채널 불일치 감시
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_P = json.load(open(os.path.join(HERE, "..", "..", "specs", "hw_params.json"), encoding="utf-8"))
IL = _P["interlock_hw"]

T_SR = 0.020            # 안전 릴레이 응답 (가정, WIR_02 표기)
T_K = 0.015             # 접촉기 개방 (가정)
T_STO = 0.004           # 드라이브 STO 반응 (가정)
T_LIMITER = 0.100       # TC2 한계 제어기 응답 (가정)

SR1_IL = ["IL_ESTOP", "IL_DOOR", "IL_OVERLOAD"]
SR2_IL = ["IL_OVERTEMP", "IL_COOLANT", "IL_H2_LEAK"]
ALARM = {"IL_ESTOP": "A001", "IL_DOOR": "A002", "IL_OVERTEMP": "A003",
         "IL_COOLANT": "A004", "IL_OVERLOAD": "A005", "IL_H2_LEAK": "A006"}


class SafetyRelay:
    """2채널 안전 릴레이 (PL d · Cat.3 구조): 입력 하나라도 열리면 즉시 OFF, 수동 리셋으로만 ON."""

    def __init__(self, name):
        self.name = name
        self.out = False
        self.discrepancy = False
        self._reset_prev = False
        self.msg = "리셋 대기"

    def update(self, ch_a, ch_b, reset, feedback_ok):
        edge = reset and not self._reset_prev            # 리셋 버튼 하강 에지 (누른 채 고정 방지)
        self._reset_prev = reset
        if ch_a != ch_b:
            self.discrepancy = True                      # 한 채널만 열림 = 배선 단선 · 접점 고장
        if not (ch_a and ch_b):
            self.out, self.msg = False, "입력 개방"
            return self.out
        if self.out:
            return self.out
        if not edge:
            if not self.msg.startswith("리셋 거부"):
                self.msg = "리셋 대기 (자동 재기동 금지)"
        elif self.discrepancy:
            self.msg = "리셋 거부: 채널 불일치 — 두 채널을 함께 열었다 닫아야 함"
        elif not feedback_ok:
            self.msg = "리셋 거부: 접촉기 용착 감지"
        else:
            self.out, self.msg = True, ""
        return self.out

    def clear_discrepancy(self):
        """두 채널이 함께 열렸다가 닫히면 불일치 기억을 지운다 (실물 릴레이 동작)."""
        self.discrepancy = False


class HwInterlock:
    def __init__(self):
        self.sr1, self.sr2 = SafetyRelay("SR1 정지군"), SafetyRelay("SR2 가열 차단군")
        self.t = 0.0
        self.k1 = self.k2 = self.k3 = False
        self.k1_weld = self.k2_weld = False               # 고장 주입용
        self.sto = True
        self._heat_off_at = self._gas_off_at = self._sr1_off_at = 0.0
        self._heat_prev = self._gas_prev = self._sr1_prev = False
        self._tc2_over_since = None
        self.trips = {k: False for k in ALARM}
        self.first_trip = {}

    # ---- 센서 → 하드와이어 접점 (True = 닫힘 = 정상)
    def contacts(self, s, sw_stop_request=False):
        ch = {}
        ch["IL_ESTOP"] = (s.get("estop_ok_a", s["estop_ok"]), s.get("estop_ok_b", s["estop_ok"]))
        door = s.get("door1_closed", s.get("door_closed", True)) and s.get("door2_closed", s.get("door_closed", True))
        ch["IL_DOOR"] = (s.get("door_ok_a", door), s.get("door_ok_b", door))
        ol = s["loadcell_n"] <= IL["IL_OVERLOAD"]["hw_trip_n"]          # 로드셀 앰프 아날로그 비교기
        ch["IL_OVERLOAD"] = (ol, ol)
        hot = s.get("tc_tool2_c", s.get("tc_tool_c", 25.0)) >= IL["IL_OVERTEMP"]["hw_trip_c"]
        if hot:
            self._tc2_over_since = self._tc2_over_since if self._tc2_over_since is not None else self.t
        else:
            self._tc2_over_since = None
        limiter_trip = self._tc2_over_since is not None and self.t - self._tc2_over_since >= T_LIMITER
        ot = not (limiter_trip or s.get("bimetal_open", False))
        ch["IL_OVERTEMP"] = (ot, ot)
        fl = s["coolant_lpm"] >= IL["IL_COOLANT"]["hw_trip_lpm"]
        ch["IL_COOLANT"] = (fl, fl)
        h2 = s.get("h2_leak_ok", True)
        ch["IL_H2_LEAK"] = (h2, h2)
        ch["SW_STOP"] = (not sw_stop_request, not sw_stop_request)       # SW 정지 요청 릴레이 (SR1 입력에 직렬)
        return ch

    def tick(self, sensors, act, reset=False, sw_stop_request=False, dt=0.001):
        self.t += dt
        ch = self.contacts(sensors, sw_stop_request)
        for k in ALARM:
            if not all(ch[k]) and not self.trips[k]:
                self.trips[k] = True
                self.first_trip.setdefault(k, self.t)
            if all(ch[k]) and reset:
                self.trips[k] = False
        a1 = all(ch[k][0] for k in SR1_IL + ["SW_STOP"])
        b1 = all(ch[k][1] for k in SR1_IL + ["SW_STOP"])
        a2 = all(ch[k][0] for k in SR2_IL)
        b2 = all(ch[k][1] for k in SR2_IL)
        for sr, a, b in ((self.sr1, a1, b1), (self.sr2, a2, b2)):
            if not a and not b:
                sr.clear_discrepancy()
        fb_ok = not (self.k1_weld or self.k2_weld)
        o1 = self.sr1.update(a1, b1, reset, fb_ok)
        o2 = self.sr2.update(a2, b2, reset, fb_ok)
        # 응답 지연: 입력이 열린 순간부터 릴레이 T_SR → 접촉기 T_K (STO는 드라이브 T_STO)
        heat_en = o1 and o2                    # K1 · K2 코일은 SR1 · SR2 출력 접점을 직렬로 거친다
        gas_en = o1 and all(ch["IL_H2_LEAK"])  # Q3 출력: SR1 그룹 + H₂ 감지기 접점
        if self._heat_prev and not heat_en:
            self._heat_off_at = self.t
        if self._gas_prev and not gas_en:
            self._gas_off_at = self.t
        if self._sr1_prev and not o1:
            self._sr1_off_at = self.t
        self._heat_prev, self._gas_prev, self._sr1_prev = heat_en, gas_en, o1
        hold_heat = (not heat_en) and self.t - self._heat_off_at < T_SR + T_K and self._heat_off_at > 0
        hold_gas = (not gas_en) and self.t - self._gas_off_at < T_SR + T_K and self._gas_off_at > 0
        self.k1 = heat_en or hold_heat or self.k1_weld
        self.k2 = heat_en or hold_heat or self.k2_weld
        self.k3 = gas_en or hold_gas
        self.sto = (not o1) and not (self._sr1_off_at > 0 and self.t - self._sr1_off_at < T_SR + T_STO)
        heat_on = self.k1 and self.k2                                    # K1 · K2 직렬
        out = dict(act)
        if not heat_on:
            out["heater_duty"] = 0.0
            out["chuck_heater_duty"] = 0.0
        if self.sto:
            out["z_vel_cmd_mm_s"] = 0.0
        if not self.k3:
            out["gas_valve"] = "OFF"
        status = {
            "interlocks": {k: ("TRIP" if self.trips[k] else "OK") for k in ALARM},
            "sr_stop_ok": o1, "sr_heat_ok": o2,
            "k_feedback_ok": fb_ok, "heater_power": heat_on, "gas_power": self.k3, "sto_state": self.sto,
            "alarms": [ALARM[k] for k in ALARM if self.trips[k]],
            "msg": {"SR1": self.sr1.msg, "SR2": self.sr2.msg},
        }
        return out, status


def normal_sensors():
    return dict(estop_ok=True, door1_closed=True, door2_closed=True, loadcell_n=44.0, tc_tool_c=250.0,
                tc_tool2_c=250.0, coolant_lpm=2.0, h2_leak_ok=True, cam_inserted=False)


def normal_act():
    return dict(heater_duty=0.5, chuck_heater_duty=0.3, z_vel_cmd_mm_s=0.2, gas_valve="N2H2_4PCT")


def powered():
    """정상 입력 + 리셋으로 출력이 켜진 HwInterlock"""
    hw = HwInterlock()
    s, a = normal_sensors(), normal_act()
    hw.tick(s, a)
    hw.tick(s, a, reset=True)
    hw.tick(s, a)
    return hw
