"""도면 공통 요소: 1920×1080 시트, 치수선, 중심선, 주기 상자, 표.

모든 좌표는 픽셀 (원점 왼쪽 위, y 아래 방향).
"""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import Rectangle, Circle, Polygon, FancyBboxPatch

FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FONT_B = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
fm.fontManager.addfont(FONT)
fm.fontManager.addfont(FONT_B)
FAMILY = fm.FontProperties(fname=FONT).get_name()
plt.rcParams["font.family"] = [FAMILY]
plt.rcParams["mathtext.fontset"] = "custom"
plt.rcParams["mathtext.rm"] = FAMILY
plt.rcParams["mathtext.it"] = FAMILY
plt.rcParams["axes.unicode_minus"] = False
INK = "#111111"
LW = 1.0
W, H = 1920, 1080


def sheet():
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis("off")
    ax.add_patch(Rectangle((8, 8), W - 16, H - 16, fill=False, lw=0.8, ec=INK))
    ax.add_patch(Rectangle((20, 20), W - 40, H - 40, fill=False, lw=2.2, ec=INK))
    return fig, ax


def save(fig, path):
    fig.savefig(path, dpi=100, facecolor="white")
    plt.close(fig)


def text(ax, x, y, s, size=11, ha="left", va="center", bold=False, color=INK, **kw):
    ax.text(x, y, s, fontsize=size * 0.75 * 1.33, ha=ha, va=va, color=color,
            fontweight="bold" if bold else "normal", **kw)


def line(ax, xs, ys, lw=LW, color=INK, ls="-", **kw):
    ax.plot(xs, ys, lw=lw, color=color, ls=ls, solid_capstyle="butt", **kw)


def centerline(ax, x0, y0, x1, y1, lw=0.7):
    line(ax, [x0, x1], [y0, y1], lw=lw, ls=(0, (14, 3, 2, 3)))


def hidden(ax, x0, y0, x1, y1, lw=0.8):
    line(ax, [x0, x1], [y0, y1], lw=lw, ls=(0, (5, 3)))


def arrow(ax, x0, y0, x1, y1, lw=0.8, color=INK, head=7):
    ax.annotate("", (x1, y1), (x0, y0), arrowprops=dict(arrowstyle="-|>,head_length=0.55,head_width=0.22",
                lw=lw, color=color, shrinkA=0, shrinkB=0, mutation_scale=head * 1.6))


def _darrow(ax, x0, y0, x1, y1):
    ax.annotate("", (x1, y1), (x0, y0), arrowprops=dict(arrowstyle="<|-|>,head_length=0.5,head_width=0.2",
                lw=0.8, color=INK, shrinkA=0, shrinkB=0, mutation_scale=11))


def dim_h(ax, x0, x1, y_obj, y_dim, label, size=11, tx=None, ext=8):
    """수평 치수. y_obj: 지시 대상 높이, y_dim: 치수선 높이"""
    s = np.sign(y_dim - y_obj) or 1
    for x in (x0, x1):
        line(ax, [x, x], [y_obj + 3 * s, y_dim + ext * s], lw=0.6)
    _darrow(ax, x0, y_dim, x1, y_dim)
    text(ax, (x0 + x1) / 2 if tx is None else tx, y_dim - 13, label, size, ha="center")


def dim_v(ax, y0, y1, x_obj, x_dim, label, size=11, side="left", ext=8):
    s = np.sign(x_dim - x_obj) or 1
    for y in (y0, y1):
        line(ax, [x_obj + 3 * s, x_dim + ext * s], [y, y], lw=0.6)
    _darrow(ax, x_dim, y0, x_dim, y1)
    if side == "left":
        text(ax, x_dim - 8, (y0 + y1) / 2, label, size, ha="right")
    else:
        text(ax, x_dim + 8, (y0 + y1) / 2, label, size, ha="left")


def leader(ax, x0, y0, x1, y1, label, size=10.5, under=True, dot=True, ha="left"):
    """지시선: (x0,y0) 대상점 → (x1,y1) 꺾임점, 수평 밑줄 위에 글자"""
    if dot:
        ax.plot([x0], [y0], "o", ms=3.2, color=INK)
    else:
        arrow(ax, x1, y1, x0, y0)
    line(ax, [x0, x1], [y0, y1], lw=0.7) if dot else None
    w = 7.6 * len(label) * size / 10.5
    if under:
        line(ax, [x1, x1 + (w if ha == "left" else -w)], [y1, y1], lw=0.7)
    text(ax, x1 + (4 if ha == "left" else -4), y1 - 11, label, size, ha=ha)


def notes(ax, x, y, w, h, title, rows, size=11.5, gap=34, title_size=13.5):
    ax.add_patch(Rectangle((x, y), w, h, fill=False, lw=1.0, ec=INK))
    text(ax, x + 16, y + 28, title, title_size, bold=True)
    line(ax, [x + 16, x + w - 16], [y + 50, y + 50], lw=0.5, color="#888888")
    for i, r in enumerate(rows):
        text(ax, x + 16, y + 80 + i * gap, r, size)


def table(ax, x, y, cols, rows, rh=27, head_h=27, size=10.5, head_bg="#e9ebee", aligns=None, lw_out=1.6):
    """cols: [(제목, 폭)], rows: [[셀...]]"""
    wtot = sum(c[1] for c in cols)
    htot = head_h + rh * len(rows)
    ax.add_patch(Rectangle((x, y), wtot, head_h, fc=head_bg, ec="none"))
    ax.add_patch(Rectangle((x, y), wtot, htot, fill=False, lw=lw_out, ec=INK))
    line(ax, [x, x + wtot], [y + head_h, y + head_h], lw=1.2)
    cx = x
    aligns = aligns or ["center"] * len(cols)
    for j, (t, w) in enumerate(cols):
        text(ax, cx + w / 2, y + head_h / 2, t, size + 0.5, ha="center", bold=True)
        if j:
            line(ax, [cx, cx], [y, y + htot], lw=0.6)
        for i, r in enumerate(rows):
            al = aligns[j]
            tx = cx + w / 2 if al == "center" else (cx + 10 if al == "left" else cx + w - 10)
            text(ax, tx, y + head_h + rh * (i + 0.5), r[j], size, ha=al)
        cx += w
    for i in range(1, len(rows)):
        line(ax, [x, x + wtot], [y + head_h + rh * i] * 2, lw=0.4, color="#777777")
    return wtot, htot


def panel(ax, x, y, w, h, title=None, fc=None):
    """회색 테두리 영상 패널 (등각 투상 등)"""
    if fc is not None:
        g = np.linspace(0, 1, 64)[:, None, None]
        top, bot = np.array([0.988, 0.992, 0.996]), np.array([0.894, 0.910, 0.933])
        ax.imshow(top * (1 - g) + bot * g, extent=(x, x + w, y + h, y), aspect="auto", zorder=0)
    ax.add_patch(Rectangle((x, y), w, h, fill=False, lw=0.8, ec="#9aa0a8"))
    if title:
        text(ax, x + 14, y + 18, title, 10.5, color="#444444")


def image(ax, img, x, y, w=None, h=None, z=1):
    hh, ww = img.shape[:2]
    w = ww if w is None else w
    h = hh if h is None else h
    ax.imshow(img, extent=(x, x + w, y + h, y), interpolation="lanczos", zorder=z)


def hatch_rect(ax, x, y, w, h, pat="///", fc="white", lw=1.2, hlw=0.6, z=2):
    plt.rcParams["hatch.linewidth"] = hlw
    ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=INK, lw=lw, hatch=pat, zorder=z))


def balloon(ax, x, y, s, r=16, size=11.5, color=INK, fc="white", tc=INK):
    ax.add_patch(Circle((x, y), r, fc=fc, ec=color, lw=1.4, zorder=6))
    text(ax, x, y, str(s), size, ha="center", bold=True, color=tc, zorder=7)
