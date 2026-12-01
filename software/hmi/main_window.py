"""HMI 메인 창 — 작업 9·10번.

화면 구성
    상단: 장비 이름 · 장비 연결 · 시뮬레이션 시간 · 배속
          단계 표시줄 · 현재 단계 / 메시지 / 진행률 · 현재값 타일 6개
    왼쪽: 레시피 입력, 운전 버튼 (START · PAUSE · STOP · 비상정지)
    가운데: 탭 [공정 모니터 (실시간 그래프 3개 + 이벤트 로그) | 비전 정렬 | 수율 예측]
    오른쪽: 인터록 9종 + 안전 릴레이, 알람 목록 (확인 · RESET · 툴 교체), 데모 고장 주입
"""
import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QGridLayout, QGroupBox, QHBoxLayout,
                               QHeaderView, QLabel, QListWidget, QMainWindow, QProgressBar,
                               QPushButton, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget,
                               QVBoxLayout, QWidget)

from software.control.recipe import Cmd
from software.control.sequencer import PAUSABLE_STEPS, RUNNING_STEPS, Step

from . import theme as T
from .controller import SimController
from .widgets import STEP_KO, InterlockPanel, RecipeForm, StepStrip, ValueTile

FAULT_BUTTONS = [
    ("door_open", "도어 열림"), ("estop", "비상정지 버튼"), ("coolant_low", "냉각수 부족"),
    ("h2_leak", "H₂ 누설"), ("overtemp", "히터 SSR 단락"), ("overload", "과하중"),
    ("cam_in", "카메라 오진입"), ("qtime_delay", "Q-time 지연"),
]

pg.setConfigOptions(antialias=True, background="w", foreground=T.INK)


def _fmt_time(sec):
    sec = max(0, int(sec))
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


class MainWindow(QMainWindow):
    def __init__(self, controller: SimController, backend_name="임시 대역 (StubBackend)"):
        super().__init__()
        self.ctl = controller
        self.setWindowTitle("Cu–Cu 하이브리드 TC 본더 — HMI")
        self.resize(1600, 960)
        self.setStyleSheet(T.QSS)
        self._last_result_n = 0
        self._last_event_n = 0
        self._tick = 0

        root = QWidget()
        self.setCentralWidget(root)
        v = QVBoxLayout(root)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(6)
        v.addLayout(self._build_header(backend_name))
        v.addWidget(self._build_step_area())
        v.addLayout(self._build_tiles())

        split = QSplitter(Qt.Horizontal)
        split.addWidget(self._build_left())
        split.addWidget(self._build_center())
        split.addWidget(self._build_right())
        split.setSizes([300, 900, 380])
        split.setChildrenCollapsible(False)
        v.addWidget(split, 1)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(50)                       # 규약 5.1: 20 Hz
        self.refresh()

    # ── 화면 만들기 ───────────────────────────────────────
    def _build_header(self, backend_name):
        h = QHBoxLayout()
        title = QLabel("Cu–Cu 하이브리드 TC 본더")
        title.setStyleSheet(f"font-size:18px; font-weight:800; color:{T.TEAL_DARK};")
        sub = QLabel(f"교육용 디지털 트윈 HMI · 장비: {backend_name}")
        sub.setStyleSheet(f"color:{T.MUTED};")
        h.addWidget(title)
        h.addSpacing(10)
        h.addWidget(sub)
        h.addStretch(1)
        self.sim_time = QLabel()
        self.sim_time.setStyleSheet("font-size:14px; font-weight:700; font-family:Consolas, monospace;")
        h.addWidget(QLabel("시뮬레이션 시간"))
        h.addWidget(self.sim_time)
        h.addSpacing(12)
        h.addWidget(QLabel("배속"))
        self.speed = QComboBox()
        self.speed.addItems(["1×", "10×", "60×"])
        self.speed.currentIndexChanged.connect(
            lambda i: self.ctl.submit(Cmd.SET_SIM_SPEED, [1, 10, 60][i]))
        h.addWidget(self.speed)
        self.actual = QLabel()
        self.actual.setStyleSheet(f"color:{T.MUTED}; min-width:170px;")
        h.addWidget(self.actual)
        return h

    def _build_step_area(self):
        box = QWidget()
        g = QGridLayout(box)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(10)
        self.strip = StepStrip()
        self.step_label = QLabel()
        self.step_label.setStyleSheet("font-size:22px; font-weight:800;")
        self.step_label.setMinimumWidth(170)
        self.msg = QLabel()
        self.msg.setStyleSheet("font-size:14px;")
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        g.addWidget(self.step_label, 0, 0, 2, 1)
        g.addWidget(self.strip, 0, 1)
        row = QHBoxLayout()
        row.addWidget(self.msg, 1)
        row.addWidget(self.progress, 1)
        g.addLayout(row, 1, 1)
        g.setColumnStretch(1, 1)
        return box

    def _build_tiles(self):
        h = QHBoxLayout()
        h.setSpacing(6)
        self.tiles = {
            "tool": ValueTile("툴 온도", "°C"), "chuck": ValueTile("척 온도", "°C"),
            "force": ValueTile("하중", "N"), "z": ValueTile("헤드 Z", "mm (상한 0)"),
            "p": ValueTile("챔버 압력", "Torr"), "q": ValueTile("Q-time", "한계 —"),
        }
        for t in self.tiles.values():
            h.addWidget(t)
        return h

    def _build_left(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        g = QGroupBox("레시피")
        gv = QVBoxLayout(g)
        self.recipe = RecipeForm()
        gv.addWidget(self.recipe)
        self.btn_apply = QPushButton("레시피 적용")
        self.btn_apply.clicked.connect(
            lambda: self.ctl.submit(Cmd.LOAD_RECIPE, self.recipe.recipe_dict()))
        gv.addWidget(self.btn_apply)
        v.addWidget(g)

        g2 = QGroupBox("운전")
        gg = QGridLayout(g2)
        self.btn_start = QPushButton("▶  START")
        self.btn_start.setObjectName("primary")
        self.btn_start.clicked.connect(self.on_start)
        self.btn_pause = QPushButton("일시정지")
        self.btn_pause.clicked.connect(self.on_pause)
        self.btn_stop = QPushButton("정지 (냉각 후)")
        self.btn_stop.clicked.connect(lambda: self.ctl.submit(Cmd.STOP))
        self.btn_estop = QPushButton("비상정지")
        self.btn_estop.setObjectName("danger")
        self.btn_estop.setMinimumHeight(44)
        self.btn_estop.clicked.connect(lambda: self.ctl.submit(Cmd.ESTOP))
        gg.addWidget(self.btn_start, 0, 0, 1, 2)
        gg.addWidget(self.btn_pause, 1, 0)
        gg.addWidget(self.btn_stop, 1, 1)
        gg.addWidget(self.btn_estop, 2, 0, 1, 2)
        v.addWidget(g2)
        v.addStretch(1)
        return w

    def _build_center(self):
        self.tabs = QTabWidget()
        mon = QSplitter(Qt.Vertical)
        self.plots = pg.GraphicsLayoutWidget()
        self._make_plots()
        mon.addWidget(self.plots)
        self.events = QListWidget()
        self.events.setSelectionMode(QAbstractItemView.NoSelection)
        mon.addWidget(self.events)
        mon.setSizes([620, 150])
        self.tabs.addTab(mon, "공정 모니터")

        self.align_view = QLabel()
        self.align_view.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.align_view.setWordWrap(True)
        self.align_view.setStyleSheet("padding:16px; font-size:13px;")
        self.tabs.addTab(self.align_view, "비전 정렬")

        self.yield_view = QLabel()
        self.yield_view.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.yield_view.setWordWrap(True)
        self.yield_view.setStyleSheet("padding:16px; font-size:13px;")
        self.tabs.addTab(self.yield_view, "수율 예측")
        return self.tabs

    def _make_plots(self):
        L = self.plots
        def plot(row, title, unit):
            p = L.addPlot(row=row, col=0)
            p.setTitle(title, color=T.INK, size="11pt")
            p.setLabel("left", unit)
            p.showGrid(x=True, y=True, alpha=0.2)
            p.setClipToView(True)
            p.setDownsampling(auto=True, mode="peak")
            p.addLegend(offset=(-10, 5), labelTextSize="9pt")
            return p
        self.p_temp = plot(0, "온도", "°C")
        self.p_force = plot(1, "하중", "N")
        self.p_z = plot(2, "헤드 Z 위치", "mm")
        self.p_z.setLabel("bottom", "시뮬레이션 시간 [s]")
        self.p_z.invertY(True)                     # 아래로 내려갈수록 + (규약 좌표)
        for p in (self.p_force, self.p_z):
            p.setXLink(self.p_temp)
        pen = lambda c, w=2, dash=False: pg.mkPen(c, width=w, style=Qt.DashLine if dash else Qt.SolidLine)
        self.c_tool = self.p_temp.plot(pen=pen(T.ORANGE), name="툴")
        self.c_chuck = self.p_temp.plot(pen=pen(T.BLUE), name="척")
        self.c_tset = self.p_temp.plot(pen=pen(T.MUTED, 1.5, True), name="설정값")
        self.c_force = self.p_force.plot(pen=pen(T.TEAL), name="로드셀")
        self.c_fset = self.p_force.plot(pen=pen(T.MUTED, 1.5, True), name="설정값")
        self.c_z = self.p_z.plot(pen=pen(T.INK, 1.6), name="Z")

    def _build_right(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        g = QGroupBox("인터록")
        gv = QVBoxLayout(g)
        self.il = InterlockPanel()
        gv.addWidget(self.il)
        v.addWidget(g)

        g2 = QGroupBox("알람")
        a = QVBoxLayout(g2)
        self.alarm_table = QTableWidget(0, 4)
        self.alarm_table.setHorizontalHeaderLabels(["코드", "수준", "내용", "확인"])
        self.alarm_table.verticalHeader().setVisible(False)
        self.alarm_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.alarm_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.alarm_table.setSelectionMode(QAbstractItemView.NoSelection)
        self.alarm_table.setMinimumHeight(140)
        a.addWidget(self.alarm_table)
        row = QHBoxLayout()
        self.btn_ack = QPushButton("알람 확인")
        self.btn_ack.clicked.connect(lambda: self.ctl.submit(Cmd.ACK_ALARM))
        self.btn_reset = QPushButton("RESET")
        self.btn_reset.clicked.connect(lambda: self.ctl.submit(Cmd.RESET))
        self.btn_tool = QPushButton("툴 교체")
        self.btn_tool.clicked.connect(lambda: self.ctl.submit(Cmd.TOOL_CHANGE))
        for b in (self.btn_ack, self.btn_reset, self.btn_tool):
            row.addWidget(b)
        a.addLayout(row)
        self.result_label = QLabel()
        self.result_label.setWordWrap(True)
        self.result_label.setStyleSheet(f"color:{T.MUTED}; font-size:11px;")
        a.addWidget(self.result_label)
        v.addWidget(g2, 1)

        g3 = QGroupBox("데모: 고장 주입")
        fg = QGridLayout(g3)
        for i, (key, name) in enumerate(FAULT_BUTTONS):
            b = QPushButton(name)
            b.setObjectName("fault")
            b.clicked.connect(lambda _=False, k=key: self.ctl.submit(Cmd.INJECT_FAULT, k))
            fg.addWidget(b, i // 2, i % 2)
        v.addWidget(g3)
        return w

    # ── 버튼 동작 ─────────────────────────────────────────
    def on_start(self):
        self.ctl.submit(Cmd.LOAD_RECIPE, self.recipe.recipe_dict())
        self.ctl.submit(Cmd.START)

    def on_pause(self):
        self.ctl.submit(Cmd.RESUME if self.ctl.rt.seq.paused else Cmd.PAUSE)

    # ── 주기 갱신 (50 ms) ─────────────────────────────────
    def refresh(self):
        snap = self.ctl.snapshot()
        st = snap["state"]
        self._tick += 1
        self._update_header(st, snap)
        self._update_tiles(st)
        self._update_buttons(st)
        self.il.update_status(st.interlocks, snap["relay_ok"], snap["sto"])
        self._update_alarms(st)
        self._update_events(snap["events"])
        self._update_results(snap["results"])
        if self._tick % 2 == 0 or st.step in ("DONE", "FAULT"):
            self._update_plots(snap["hist"])
        self._update_tabs(st)

    def _update_header(self, st, snap):
        self.sim_time.setText(_fmt_time(st.t_s))
        idx = {1: 0, 10: 1, 60: 2}.get(st.sim_speed, 0)
        if self.speed.currentIndex() != idx:
            self.speed.blockSignals(True)
            self.speed.setCurrentIndex(idx)
            self.speed.blockSignals(False)
        txt = f"실제 {snap['actual_speed']:.0f}×"
        if snap["skipping"]:
            txt += " · 정상상태 빨리감기"
        self.actual.setText(txt)
        fault = st.step == "FAULT"
        self.strip.set_step(st.step, fault=fault)
        name = STEP_KO.get(st.step, st.step)
        if st.paused:
            name += " (일시정지)"
        self.step_label.setText(name)
        self.step_label.setStyleSheet(
            f"font-size:22px; font-weight:800; color:{T.RED if fault else T.TEAL_DARK};")
        self.msg.setText(st.message)
        self.progress.setValue(int(st.step_progress * 1000))

    def _update_tiles(self, st):
        t = self.tiles
        tset = f"설정 {st.t_set_c:.0f} °C" if st.t_set_c is not None else "히터 OFF"
        t["tool"].set(f"{st.t_tool_c:.1f}", tset,
                      T.RED if st.t_tool_c > 400 else None)
        t["chuck"].set(f"{st.t_chuck_c:.1f}", "°C")
        fs = f"설정 {st.force_set_n:.1f} N" if st.force_set_n else "하중 제어 OFF"
        t["force"].set(f"{st.force_n:.2f}", fs, T.RED if st.force_n > 50 else None)
        t["z"].set(f"{st.z_mm:.3f}", "mm (상한 0, 아래 +)")
        t["p"].set(f"{st.p_chamber_torr:.1e}", f"Torr · 가스 {st.gas_mode}")
        lim = st.recipe["qtime_limit_min"]
        if st.qtime_elapsed_s is None:
            t["q"].set("—", f"한계 {lim:.0f} min")
        else:
            q = st.qtime_elapsed_s / 60
            col = T.RED if q > lim else (T.AMBER if q > 0.8 * lim else None)
            t["q"].set(f"{q:.1f} min", f"한계 {lim:.0f} min", col)

    def _update_buttons(self, st):
        step = Step(st.step)
        idle = step in (Step.IDLE, Step.DONE)
        self.btn_start.setEnabled(idle)
        self.btn_apply.setEnabled(idle)
        self.recipe.set_enabled(idle)
        self.btn_pause.setEnabled(step in PAUSABLE_STEPS or st.paused)
        self.btn_pause.setText("재개" if st.paused else "일시정지")
        self.btn_stop.setEnabled(step in RUNNING_STEPS)
        self.btn_reset.setEnabled(step == Step.FAULT)
        self.btn_tool.setEnabled(step in (Step.IDLE, Step.DONE, Step.FAULT))

    def _update_alarms(self, st):
        rows = list(reversed(st.alarms))
        tb = self.alarm_table
        tb.setRowCount(len(rows))
        for i, a in enumerate(rows):
            col = T.LEVEL_COLOR.get(a["level"], T.INK)
            vals = [a["code"], a["level"], a["msg"], "✓" if a["acked"] else "미확인"]
            for j, val in enumerate(vals):
                it = QTableWidgetItem(val)
                if j in (0, 1):
                    it.setForeground(pg.mkColor(col))
                tb.setItem(i, j, it)
        tb.resizeColumnToContents(0)
        tb.resizeColumnToContents(1)
        tb.resizeColumnToContents(3)

    def _update_events(self, events):
        if len(events) == self._last_event_n and self.events.count():
            return
        self._last_event_n = len(events)
        self.events.clear()
        for e in reversed(events[-60:]):
            t = e.get("t_s", "")
            t = f"{t:8.1f} s" if isinstance(t, float) else "        "
            code = f" [{e['alarm_code']}]" if e.get("alarm_code") else ""
            self.events.addItem(f"{t}  {e['event']}{code}")

    def _update_results(self, results):
        if len(results) == self._last_result_n:
            return
        self._last_result_n = len(results)
        if results:
            _, cmd, ok, msg = results[-1]
            self.result_label.setText(f"마지막 명령: {cmd} → {'성공' if ok else '거부'} · {msg}")
            self.result_label.setStyleSheet(
                f"color:{T.GREEN if ok else T.RED}; font-size:11px;")

    def _update_plots(self, h):
        t = h["t"]
        if len(t) == 0:
            for c in (self.c_tool, self.c_chuck, self.c_tset, self.c_force, self.c_fset, self.c_z):
                c.setData([], [])
            return
        self.c_tool.setData(t, h["t_tool"])
        self.c_chuck.setData(t, h["t_chuck"])
        self.c_tset.setData(t, h["t_set"], connect="finite")
        self.c_force.setData(t, h["force"])
        self.c_fset.setData(t, h["force_set"], connect="finite")
        self.c_z.setData(t, h["z"])

    def _update_tabs(self, st):
        a = st.align
        if a:
            self.align_view.setText(
                f"<h3>최근 정렬 결과 ({a.get('attempt', '?')}회차)</h3>"
                f"Δx = {a['dx_um']:+.3f} µm<br>Δy = {a['dy_um']:+.3f} µm<br>"
                f"Δθ = {a['dtheta_deg']:+.5f}°<br>판정: <b>{'OK (±1 µm 이내)' if a['ok'] else 'NG → 보정 후 재측정'}</b>"
                f"<p style='color:{T.MUTED}'>정렬 영상과 오차 그래프는 작업 11번에서 이 탭에 추가됩니다.</p>")
        else:
            self.align_view.setText(f"<p style='color:{T.MUTED}'>아직 정렬하지 않았습니다. "
                                    "작업 11번에서 마크 영상·NCC 검출·보정 과정을 이 탭에 표시합니다.</p>")
        y = st.yield_pred
        if y:
            lo, hi = y["yield_ci95"]
            self.yield_view.setText(
                f"<h3>예측 수율 {y['yield'] * 100:.1f} %</h3>"
                f"95 % 구간 {lo * 100:.1f} – {hi * 100:.1f} %<br>"
                f"공칭 접합 면적률 {y['area_ratio_mean'] * 100:.1f} % · 계면 온도 {y['interface_temp_c']:.0f} °C"
                f"<p style='color:{T.MUTED}'>웨이퍼 맵은 작업 12번에서 이 탭에 추가됩니다.</p>")
        else:
            self.yield_view.setText(f"<p style='color:{T.MUTED}'>공정이 끝나면 레시피 기준 예측 수율이 표시됩니다. "
                                    "작업 12번에서 웨이퍼 맵을 추가합니다.</p>")

    def closeEvent(self, ev):
        self.timer.stop()
        self.ctl.stop_thread()
        super().closeEvent(ev)
