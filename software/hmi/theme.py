"""HMI 색상·스타일 (밝은 산업용 화면). 색만 보고 판단하지 않도록 상태는 항상 글자로도 표시한다."""
INK = "#1B2633"
MUTED = "#6B7A8C"
BG = "#F4F6F9"
PANEL = "#E7ECF2"
LINE = "#D3DAE3"
TEAL = "#0F8FA8"
TEAL_DARK = "#0B6B7E"
TEAL_SOFT = "#CDEBF1"
ORANGE = "#D9692B"
BLUE = "#2F6DB5"
GREEN = "#1E8E4E"
GREEN_SOFT = "#D7F0E1"
AMBER = "#B7791F"
AMBER_SOFT = "#FBEFD5"
RED = "#C0392B"
RED_SOFT = "#F6D9D5"

LEVEL_COLOR = {"INFO": MUTED, "WARN": AMBER, "FAULT": RED, "ESTOP": RED}

QSS = f"""
QWidget {{ background:{BG}; color:{INK}; font-size:12px; }}
QGroupBox {{ border:1px solid {LINE}; border-radius:6px; margin-top:14px; padding:8px 8px 6px 8px;
            background:white; font-weight:600; }}
QGroupBox::title {{ subcontrol-origin: margin; left:10px; padding:0 4px; color:{TEAL_DARK}; }}
QGroupBox QWidget {{ background:white; }}
QFrame#tile {{ background:white; border:1px solid {LINE}; border-radius:6px; }}
QFrame#tile QLabel {{ background:white; }}
QPushButton {{ background:white; border:1px solid {LINE}; border-radius:5px; padding:6px 10px; }}
QPushButton:hover {{ border-color:{TEAL}; }}
QPushButton:disabled {{ color:#A9B4C0; background:#F1F3F6; }}
QPushButton#primary {{ background:{TEAL}; color:white; border:none; font-weight:700; }}
QPushButton#primary:disabled {{ background:#9FC7D0; }}
QPushButton#danger {{ background:{RED}; color:white; border:none; font-weight:700; font-size:14px; }}
QPushButton#fault {{ font-size:11px; padding:4px 6px; }}
QTabWidget::pane {{ border:1px solid {LINE}; border-radius:6px; background:white; }}
QTabBar::tab {{ padding:6px 14px; background:{PANEL}; border-top-left-radius:5px; border-top-right-radius:5px; margin-right:2px; }}
QTabBar::tab:selected {{ background:white; color:{TEAL_DARK}; font-weight:700; }}
QTableWidget, QListWidget {{ background:white; border:1px solid {LINE}; border-radius:4px; }}
QHeaderView::section {{ background:{PANEL}; border:none; padding:4px; font-weight:600; }}
QProgressBar {{ border:1px solid {LINE}; border-radius:4px; background:white; height:10px; text-align:center; }}
QProgressBar::chunk {{ background:{TEAL}; border-radius:3px; }}
QDoubleSpinBox, QLineEdit, QComboBox {{ background:white; border:1px solid {LINE}; border-radius:4px; padding:2px 4px; }}
"""
