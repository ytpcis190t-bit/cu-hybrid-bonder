"""공정 로그 CSV — 인터페이스 규약 9장.

100 ms 간격 + 이벤트가 생기면 즉시 한 줄, 공정 종료 시 요약 한 줄.
"""
import csv
import json
import time
from pathlib import Path

COLUMNS = ["t_s", "step", "t_tool_c", "t_chuck_c", "t_set_c", "force_n", "force_set_n", "z_mm",
           "p_chamber_torr", "gas_mode", "qtime_elapsed_s", "heater_duty", "event", "alarm_code"]


class ProcessLogger:
    def __init__(self, folder="logs", period_s=0.1, enabled=True):
        self.folder = Path(folder)
        self.period_s = period_s
        self.enabled = enabled
        self.path = None
        self._fh = None
        self._w = None
        self._last_t = -1e9
        self.rows = []          # 메모리 사본 (테스트·HMI 용, 이벤트만 보관)

    def open(self, recipe_name):
        if not self.enabled:
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        self.path = self.folder / f"{stamp}_{recipe_name}.csv"
        self._fh = open(self.path, "w", newline="", encoding="utf-8-sig")
        self._w = csv.writer(self._fh)
        self._w.writerow(COLUMNS)
        self._last_t = -1e9

    def sample(self, row: dict, force=False):
        """주기 기록. force=True 이거나 이벤트가 있으면 주기와 상관없이 기록."""
        is_event = bool(row.get("event") or row.get("alarm_code"))
        if is_event:
            self.rows.append(row)
        if not (force or is_event or row["t_s"] - self._last_t >= self.period_s - 1e-9):
            return
        self._last_t = row["t_s"]
        if self._w:
            self._w.writerow([_fmt(row.get(c, "")) for c in COLUMNS])

    def summary(self, data: dict):
        self.rows.append({"event": "SUMMARY", **data})
        if self._w:
            self._w.writerow(["SUMMARY", json.dumps(data, ensure_ascii=False, default=str)])

    def close(self):
        if self._fh:
            self._fh.close()
            self._fh = None
            self._w = None


def _fmt(v):
    if isinstance(v, float):
        return f"{v:.4g}" if abs(v) < 1e-2 and v != 0 else f"{v:.3f}"
    return v
