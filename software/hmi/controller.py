"""HMI 시뮬레이션 컨트롤러 — 화면(Qt)과 런타임 사이의 중간 계층.

- 런타임(시퀀서 + 장비)을 배경 스레드에서 배속에 맞춰 돌린다.
- HMI 명령은 큐에 넣었다가 계산 사이사이에 안전하게 적용한다.
- 화면은 50 ms 마다 snapshot() 만 읽는다 (Qt 를 몰라도 되는 순수 파이썬이라 테스트하기 쉽다).

배속: 목표 시뮬레이션 시간 = 배속 × 실제 경과 시간.
      1 ms 계산이 따라가지 못하면 남는 시간을 정상상태 유지 구간에서만 빨리감기로 메운다.
"""
import threading
import time
from collections import deque

import numpy as np

from software.control.recipe import Cmd
from software.control.runtime import ProcessRuntime
from software.control.sequencer import Step

HIST_FIELDS = ("t", "t_tool", "t_chuck", "t_set", "force", "force_set", "z", "p")


class SimController:
    def __init__(self, runtime: ProcessRuntime, history_dt_s=0.1, history_len=40000):
        self.rt = runtime
        self.history_dt_s = history_dt_s
        self._lock = threading.Lock()
        self._cmds = deque()
        self.results = deque(maxlen=20)        # (시각, 명령, 성공, 메시지)
        self.hist = {k: deque(maxlen=history_len) for k in HIST_FIELDS}
        self.actual_speed = 0.0
        self.skipped_total_s = 0.0
        self.last_skip_s = 0.0
        self._thread = None
        self._stop = threading.Event()
        self._record()

    # ── 명령 ──────────────────────────────────────────────
    def submit(self, cmd, arg=None):
        with self._lock:
            self._cmds.append((Cmd(cmd), arg))

    def _apply_commands(self):
        while True:
            with self._lock:
                if not self._cmds:
                    return
                cmd, arg = self._cmds.popleft()
            if cmd == Cmd.START and self.rt.seq.step in (Step.IDLE, Step.DONE):
                self.clear_history()
            ok, msg = self.rt.command(cmd, arg)
            self.results.append((self.rt.t_s, cmd.value, ok, msg))

    def clear_history(self):
        for d in self.hist.values():
            d.clear()
        self.skipped_total_s = 0.0

    # ── 시뮬레이션 진행 ───────────────────────────────────
    def _record(self):
        s, sp = self.rt.sensors, self.rt.sp
        if s is None:
            return
        h = self.hist
        h["t"].append(self.rt.t_s)
        h["t_tool"].append(s.tc_tool_c)
        h["t_chuck"].append(s.tc_chuck_c)
        h["t_set"].append(np.nan if sp.t_set_c is None else sp.t_set_c)
        h["force"].append(s.loadcell_n)
        h["force_set"].append(sp.force_set_n if sp.mode.value == "FORCE_CTRL" else np.nan)
        h["z"].append(s.z_enc_mm)
        h["p"].append(s.p_chamber_torr)

    def advance(self, wall_dt_s, budget_frac=0.85):
        """실제 시간 wall_dt_s 동안 진행할 만큼 시뮬레이션한다. 실제로 진행한 시뮬레이션 시간 [s] 반환."""
        self._apply_commands()
        target = self.rt.seq.sim_speed * wall_dt_s
        t0_wall = time.perf_counter()
        done = 0.0
        while done < target - 1e-9:
            chunk = min(self.history_dt_s, target - done)
            self.rt.run_for(chunk)
            done += chunk
            self._record()
            self._apply_commands()
            if time.perf_counter() - t0_wall > budget_frac * wall_dt_s:
                break
        self.last_skip_s = 0.0
        deficit = target - done
        if deficit > 1.0:
            sk = self.rt.skip_steady(deficit)
            if sk > 0:
                done += sk
                self.last_skip_s = sk
                self.skipped_total_s += sk
                self._record()
        elapsed = max(time.perf_counter() - t0_wall, wall_dt_s)
        self.actual_speed = 0.8 * self.actual_speed + 0.2 * (done / elapsed)
        return done

    # ── 배경 스레드 ───────────────────────────────────────
    def start_thread(self, tick_s=0.05):
        if self._thread and self._thread.is_alive():
            return

        def loop():
            last = time.perf_counter()
            while not self._stop.is_set():
                now = time.perf_counter()
                self.advance(min(now - last, 0.2))
                last = now
                spare = tick_s - (time.perf_counter() - now)
                if spare > 0:
                    time.sleep(spare)

        self._stop.clear()
        self._thread = threading.Thread(target=loop, name="sim", daemon=True)
        self._thread.start()

    def stop_thread(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)

    # ── 화면용 스냅샷 ─────────────────────────────────────
    def snapshot(self, n_events=120):
        """화면이 읽어 갈 현재 상태. 이력은 numpy 배열 사본."""
        with self._lock:
            hist = {k: np.fromiter(v, float) for k, v in self.hist.items()}
        seq = self.rt.seq
        events = [r for r in seq.logger.rows if r.get("event")][-n_events:]
        return {
            "state": self.rt.state(),
            "hist": hist,
            "events": events,
            "results": list(self.results),
            "actual_speed": self.actual_speed,
            "skipping": self.last_skip_s > 0,
            "skipped_total_s": self.skipped_total_s,
            "relay_ok": getattr(self.rt.sensors, "safety_relay_ok", True),
            "sto": self.rt.fw.sto_active,
            "hw_trips": self.rt.fw.hw_trips,
            "hw": {"sr1": getattr(self.rt.sensors, "sr_stop_ok", True),
                   "sr2": getattr(self.rt.sensors, "sr_heat_ok", True),
                   "sto": self.rt.fw.sto_active, "heater": not self.rt.fw.hw_heater_cut,
                   "gas": getattr(self.rt.fw, "gas_power", True), "rtt_ms": getattr(self.rt.fw, "rtt_ms", 0.0),
                   "msg": getattr(self.rt.fw, "relay_msg", "")},
        }
