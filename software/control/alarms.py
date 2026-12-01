"""알람 코드·수준과 알람 관리 — 인터페이스 규약 8.1, 8.2."""
from dataclasses import dataclass
from enum import IntEnum


class Level(IntEnum):
    INFO = 0
    WARN = 1
    FAULT = 2
    ESTOP = 3


# 코드 → (수준, 메시지)
ALARMS = {
    "A001": (Level.ESTOP, "비상정지 버튼 눌림"),
    "A002": (Level.FAULT, "동작 중 도어 열림"),
    "A003": (Level.FAULT, "과열 (SW: 툴 410 °C · 열전대 차 15 °C / HW: TC2 · 바이메탈 430 °C)"),
    "A004": (Level.FAULT, "냉각수 유량 부족"),
    "A005": (Level.FAULT, "과하중 (SW 55 N · HW 90 N)"),
    "A006": (Level.ESTOP, "H₂ 누설 감지"),
    "A007": (Level.WARN, "Q-time 초과 → 재환원"),
    "A008": (Level.FAULT, "카메라 진입 중 헤드가 안전 높이 아래"),
    "A009": (Level.WARN, "툴 60 °C 이상 — 교체 잠금"),
    "A010": (Level.FAULT, "히터 감시: 명령 0 인데 온도 상승 (MOSFET 단락 의심) → SW 정지 요청"),
    "A101": (Level.WARN, "레시피 범위 오류"),
    "A102": (Level.WARN, "현재 단계에서 허용되지 않는 명령"),
    "A201": (Level.FAULT, "환원 온도 도달 시간 초과"),
    "A202": (Level.FAULT, "본딩 온도 도달 시간 초과"),
    "A301": (Level.FAULT, "정렬 3회 실패"),
    "A302": (Level.FAULT, "가접합 하중 도달 시간 초과"),
    "A303": (Level.FAULT, "툴 접촉 감지 실패"),
    "A401": (Level.FAULT, "배기 시간 초과"),
    "A501": (Level.FAULT, "냉각 시간 초과"),
    "A901": (Level.WARN, "통신 지연 > 8 ms (명령 왕복)"),
    "A902": (Level.FAULT, "통신 지연 > 11 ms — 하중 제어 정지 · 후퇴"),
    "A903": (Level.FAULT, "Q-time 재초과 — 공정 중단"),
    "A904": (Level.FAULT, "제어 주기 초과"),
    "A905": (Level.FAULT, "시퀀서 내부 오류"),
}


@dataclass
class Alarm:
    code: str
    level: Level
    msg: str
    t_s: float
    acked: bool = False
    active: bool = True       # 원인이 아직 남아 있는지

    def to_dict(self):
        return {"code": self.code, "level": self.level.name, "msg": self.msg,
                "t_s": round(self.t_s, 3), "acked": self.acked, "active": self.active}


class AlarmManager:
    def __init__(self):
        self.alarms: list[Alarm] = []

    def raise_(self, code, t_s, detail=""):
        """같은 코드의 알람이 아직 끝나지 않았으면(확인 전이거나 원인이 남아 있음) 새로 쌓지 않는다.

        확인(ACK)한 뒤에도 원인이 계속 남아 있으면 같은 알람을 유지한다 — 원인이 사라졌다가
        다시 생겼을 때만 새 알람이 된다. 새로 생기면 Alarm 반환.
        """
        for a in self.alarms:
            if a.code == code and (not a.acked or a.active):
                a.active = True
                return None
        level, msg = ALARMS[code]
        a = Alarm(code, level, msg + (f" — {detail}" if detail else ""), t_s)
        self.alarms.append(a)
        return a

    def clear_condition(self, code):
        for a in self.alarms:
            if a.code == code:
                a.active = False

    def ack(self, code=None):
        for a in self.alarms:
            if code is None or a.code == code:
                a.acked = True

    def blocking(self):
        """리셋을 막는 알람: FAULT 이상이면서 확인 전이거나 원인이 남아 있는 것."""
        return [a for a in self.alarms if a.level >= Level.FAULT and (not a.acked or a.active)]

    def purge_cleared(self):
        """확인됐고 원인도 사라진 알람은 목록에서 지운다 (로그에는 이미 남아 있음)."""
        self.alarms = [a for a in self.alarms if not (a.acked and not a.active)]

    def visible(self):
        return [a.to_dict() for a in self.alarms]
