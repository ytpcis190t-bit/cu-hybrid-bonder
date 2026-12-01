"""HMI 부품: 단계 표시줄, 현재값 타일, 인터록 표시등, 레시피 입력."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFormLayout, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget)

from software.control.recipe import RANGES, Recipe

from . import theme as T

STEP_NAMES = [
    ("LOADLOCK_PURGE", "퍼지"), ("REDUCTION", "환원"), ("ALIGN", "정렬"), ("TACK", "가접합"),
    ("PUMPDOWN", "배기"), ("BOND", "본딩"), ("COOL", "냉각"), ("UNLOAD", "언로드"), ("DONE", "완료"),
]
STEP_KO = dict(STEP_NAMES) | {"IDLE": "대기", "FAULT": "FAULT"}


class StepStrip(QWidget):
    """공정 단계 9칸. 지나간 단계 · 현재 단계 · 남은 단계를 색으로 구분한다."""

    def __init__(self):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.cells = []
        for key, name in STEP_NAMES:
            lab = QLabel(name)
            lab.setAlignment(Qt.AlignCenter)
            lab.setMinimumHeight(30)
            lay.addWidget(lab)
            self.cells.append((key, lab))
        self.set_step("IDLE")

    def set_step(self, step, fault=False):
        keys = [k for k, _ in STEP_NAMES]
        cur = keys.index(step) if step in keys else -1
        for i, (_, lab) in enumerate(self.cells):
            if fault:
                bg, fg = (T.RED_SOFT, T.RED) if i == self._last else (T.PANEL, T.MUTED)
            elif i < cur or step == "DONE":
                bg, fg = T.TEAL_SOFT, T.TEAL_DARK
            elif i == cur:
                bg, fg = T.TEAL, "white"
            else:
                bg, fg = T.PANEL, T.MUTED
            lab.setStyleSheet(f"background:{bg}; color:{fg}; border-radius:4px; font-weight:600;")
        if not fault:
            self._last = cur

    _last = -1


class ValueTile(QFrame):
    def __init__(self, title, unit):
        super().__init__()
        self.setObjectName("tile")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(0)
        t = QLabel(title)
        t.setStyleSheet(f"color:{T.MUTED}; font-size:11px;")
        self.value = QLabel("—")
        self.value.setStyleSheet(f"color:{T.INK}; font-size:20px; font-weight:700;")
        self.unit = QLabel(unit)
        self.unit.setStyleSheet(f"color:{T.MUTED}; font-size:11px;")
        lay.addWidget(t)
        lay.addWidget(self.value)
        lay.addWidget(self.unit)

    def set(self, text, sub=None, color=None):
        self.value.setText(text)
        self.value.setStyleSheet(f"color:{color or T.INK}; font-size:20px; font-weight:700;")
        if sub is not None:
            self.unit.setText(sub)


IL_LABELS = [
    ("IL_ESTOP", "비상정지", "HW SR1"), ("IL_DOOR", "도어 (로드락·뚜껑)", "HW SR1"),
    ("IL_OVERLOAD", "과하중", "SW 55 · HW 90 N"), ("IL_OVERTEMP", "과열", "SW 410 · HW 430 °C"),
    ("IL_COOLANT", "냉각수 유량", "HW SR2"), ("IL_H2_LEAK", "H₂ 누설", "HW SR2"),
    ("IL_HEATER_WATCH", "히터 감시", "SW → SR1"), ("IL_DELAY", "통신 지연", "SW"),
    ("IL_CAM_HEAD", "카메라–헤드", "SW"), ("IL_QTIME", "Q-time", "SW"),
    ("IL_TOOL_HOT", "툴 고온 잠금", "SW"),
]


class InterlockPanel(QWidget):
    """인터록 표시등 + 안전 릴레이(SR1 정지군 · SR2 가열 차단군) 상태 — 회로도 WIR_02."""

    def __init__(self):
        super().__init__()
        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(2)
        self.dots = {}
        for i, (key, name, kind) in enumerate(IL_LABELS):
            dot = QLabel("●")
            nm = QLabel(name)
            nm.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            kd = QLabel(kind)
            kd.setStyleSheet(f"color:{T.MUTED}; font-size:10px;")
            g.addWidget(dot, i // 2, (i % 2) * 3)
            g.addWidget(nm, i // 2, (i % 2) * 3 + 1)
            g.addWidget(kd, i // 2, (i % 2) * 3 + 2)
            self.dots[key] = dot
        g.setColumnStretch(1, 1)
        g.setColumnStretch(4, 1)
        row = (len(IL_LABELS) + 1) // 2
        self.relay = QLabel()
        self.power = QLabel()
        self.power.setStyleSheet(f"color:{T.MUTED}; font-size:11px;")
        g.addWidget(self.relay, row, 0, 1, 6)
        g.addWidget(self.power, row + 1, 0, 1, 6)
        self.update_status({}, {})

    def update_status(self, status, hw):
        for key, dot in self.dots.items():
            trip = status.get(key) == "TRIP"
            dot.setStyleSheet(f"color:{T.RED if trip else T.GREEN}; font-size:13px;")
        sr1, sr2 = hw.get("sr1", True), hw.get("sr2", True)
        ok = sr1 and sr2
        txt = (f"SR1 정지군 {'정상' if sr1 else '차단'} · SR2 가열 차단군 {'정상' if sr2 else '차단'}")
        if hw.get("sto"):
            txt += " · STO"
        self.relay.setText(txt)
        self.relay.setStyleSheet(
            f"color:{'white' if not ok else T.GREEN}; background:{T.RED if not ok else T.GREEN_SOFT};"
            "border-radius:4px; padding:3px 6px; font-weight:600;")
        p = (f"히터 전원 {'ON' if hw.get('heater', True) else 'OFF'} · 가스 밸브 전원 "
             f"{'ON' if hw.get('gas', True) else 'OFF'} · 명령 왕복 {hw.get('rtt_ms', 0):.0f} ms")
        if hw.get("msg") and not ok:
            p += f" · {hw['msg']}"
        self.power.setText(p)


# 레시피 입력 필드: (필드, 라벨, 단위, 소수 자리)
RECIPE_FIELDS = [
    ("bond_temp_c", "본딩 온도", "°C", 0),
    ("bond_force_n", "본딩 하중", "N", 1),
    ("bond_time_min", "본딩 시간", "min", 1),
    ("tack_force_n", "가접합 하중", "N", 1),
    ("reduce_temp_c", "환원 온도", "°C", 0),
    ("reduce_time_s", "환원 시간", "s", 0),
    ("qtime_limit_min", "Q-time 한계", "min", 1),
    ("rq_nm", "표면 거칠기 Rq", "nm", 1),
    ("f111", "(111) 배향 비율", "", 2),
    ("delta_t_tool_chuck_k", "툴–척 ΔT", "K", 0),
    ("cool_target_c", "냉각 종료 온도", "°C", 0),
    ("purge_time_s", "퍼지 시간", "s", 0),
]

# 60× 배속 + 정상상태 빨리감기로 본딩 30 min 공정도 실제 약 35 s 에 끝난다
PRESETS = {
    "표준 (Liu 조건 250 °C · 44 N · 30 min)": {},
    "불량 유도: 표면 거칠기 Rq 4.0 nm": {"rq_nm": 4.0},
    "불량 유도: 툴–척 ΔT 20 K": {"delta_t_tool_chuck_k": 20},
    "고온 실습: 300 °C · 10 min": {"bond_temp_c": 300, "bond_time_min": 10},
    "빠른 시험 (본딩 1 min — 수율 낮게 나옴)": {"bond_time_min": 1.0, "reduce_time_s": 20,
                                       "purge_time_s": 3},
}


class RecipeForm(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.preset = QComboBox()
        self.preset.addItems(PRESETS)
        self.preset.currentTextChanged.connect(self.apply_preset)
        v.addWidget(self.preset)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        form.setVerticalSpacing(4)
        self.name = QLineEdit("demo")
        form.addRow("레시피 이름", self.name)
        self.boxes = {}
        for key, label, unit, dec in RECIPE_FIELDS:
            box = QDoubleSpinBox()
            lo, hi = RANGES[key]
            box.setRange(lo, hi)
            box.setDecimals(dec)
            box.setSingleStep(10 ** -dec if dec else (10 if hi > 100 else 1))
            if unit:
                box.setSuffix(f" {unit}")
            box.setToolTip(f"허용 범위 {lo}–{hi} {unit}")
            box.valueChanged.connect(self.changed)
            form.addRow(label, box)
            self.boxes[key] = box
        v.addLayout(form)
        self.apply_preset(self.preset.currentText())

    def apply_preset(self, name):
        base = Recipe()
        vals = {**base.to_dict(), **PRESETS[name]}
        for key, box in self.boxes.items():
            box.setValue(vals[key])
        short = {"표준": "standard", "불량": "defect", "고온": "hightemp", "빠른": "quick"}
        self.name.setText(short.get(name.split(" ")[0].replace(":", ""), "recipe"))

    def recipe_dict(self):
        d = {k: b.value() for k, b in self.boxes.items()}
        d["name"] = self.name.text().strip() or "recipe"
        return d

    def set_enabled(self, on):
        for b in self.boxes.values():
            b.setEnabled(on)
        self.preset.setEnabled(on)
        self.name.setEnabled(on)
