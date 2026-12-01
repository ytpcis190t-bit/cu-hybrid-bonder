"""레시피와 HMI 명령 — 인터페이스 규약 4장."""
from dataclasses import asdict, dataclass, fields
from enum import Enum


@dataclass
class Recipe:
    bond_temp_c: float = 250.0
    bond_force_n: float = 44.0
    bond_time_min: float = 30.0
    tack_force_n: float = 5.0
    reduce_temp_c: float = 150.0
    reduce_time_s: float = 120.0
    qtime_limit_min: float = 10.0
    rq_nm: float = 2.5
    f111: float = 0.97
    delta_t_tool_chuck_k: float = 0.0
    cool_target_c: float = 100.0
    purge_time_s: float = 30.0         # 로드락 N₂ 퍼지 시간 [가정] 체적 3회 교환 18 s + 여유 (규약 v0.6)
    name: str = "default"

    def to_dict(self):
        return asdict(self)


# 허용 범위 (규약 4.1)
RANGES = {
    "bond_temp_c": (25, 400),
    "bond_force_n": (1, 50),
    "bond_time_min": (0.1, 120),       # 0.1 min 은 시험·데모용 최소값
    "tack_force_n": (1, 10),
    "reduce_temp_c": (150, 250),
    "reduce_time_s": (5, 600),
    "qtime_limit_min": (1, 30),
    "rq_nm": (1.0, 12.0),
    "f111": (0.2, 1.0),
    "delta_t_tool_chuck_k": (0, 30),
    "cool_target_c": (60, 150),
    "purge_time_s": (1, 120),
}


def validate(recipe: Recipe):
    """범위를 벗어난 필드 목록을 돌려준다. 빈 목록이면 통과."""
    errors = []
    for f in fields(recipe):
        if f.name in RANGES:
            lo, hi = RANGES[f.name]
            v = getattr(recipe, f.name)
            if not (lo <= v <= hi):
                errors.append(f"{f.name}={v} (허용 {lo}–{hi})")
    if recipe.tack_force_n >= recipe.bond_force_n:
        errors.append("tack_force_n 은 bond_force_n 보다 작아야 함")
    return errors


class Cmd(str, Enum):
    LOAD_RECIPE = "LOAD_RECIPE"
    START = "START"
    PAUSE = "PAUSE"
    RESUME = "RESUME"
    STOP = "STOP"
    ESTOP = "ESTOP"
    ACK_ALARM = "ACK_ALARM"
    RESET = "RESET"
    SET_SIM_SPEED = "SET_SIM_SPEED"
    INJECT_FAULT = "INJECT_FAULT"
    CLEAR_FAULTS = "CLEAR_FAULTS"      # 데모: 주입한 고장 원인 제거 (도어 닫기, 냉각수 복구 …)
    TOOL_CHANGE = "TOOL_CHANGE"
