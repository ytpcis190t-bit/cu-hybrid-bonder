"""웨이퍼 맵 그리기 (HMI 수율 탭, 보고서 그림용).

중간고사 maps.py 는 리눅스 폰트 경로를 찾다가 Windows 에서 오류가 났다.
여기서는 운영체제별로 있는 한글 폰트를 순서대로 찾는다.
"""
import matplotlib
from matplotlib import font_manager
from matplotlib.patches import Circle, Patch, Rectangle

COLORS = {"pass": "#16A6C2", "fail_area": "#E07A3F", "fail_particle": "#9AA7B4"}
LABELS = {
    "pass": "합격 (접합 면적률 ≥ 80 %)",
    "fail_area": "불량: 접합 면적 부족",
    "fail_particle": "불량: 입자 결함",
}
_KOREAN_FONTS = ["Malgun Gothic", "AppleGothic", "Noto Sans CJK KR", "NanumGothic"]


def use_korean_font():
    """설치된 한글 폰트 중 첫 번째를 matplotlib 기본 폰트로 지정한다. 없으면 그대로 둔다."""
    installed = {f.name for f in font_manager.fontManager.ttflist}
    for name in _KOREAN_FONTS:
        if name in installed:
            matplotlib.rcParams["font.family"] = name
            matplotlib.rcParams["axes.unicode_minus"] = False
            return name
    return None


def draw_wafer_map(ax, result, title=None, die_mm=10.0, wafer_mm=150.0):
    """predict() 결과를 받아 ax 에 웨이퍼 맵을 그린다."""
    half = wafer_mm / 2
    ax.add_patch(Circle((0, 0), half, fc="#F3F6F9", ec="#5D7185", lw=1.2))
    for (x, y), state in zip(result["die_xy_mm"], result["pass_map"]):
        ax.add_patch(Rectangle((x - die_mm / 2 + 0.4, y - die_mm / 2 + 0.4),
                               die_mm - 0.8, die_mm - 0.8,
                               fc=COLORS[state], ec="white", lw=0.6))
    ax.set_xlim(-half - 3, half + 3)
    ax.set_ylim(-half - 3, half + 3)
    ax.set_aspect("equal")
    ax.axis("off")
    n_pass = int((result["pass_map"] == "pass").sum())
    n_all = len(result["pass_map"])
    if title:
        ax.set_title(title, fontsize=12, color="#092958", fontweight="bold")
    ax.text(0, -half - 15, f"수율 {result['map_yield'] * 100:.1f} %  ({n_pass}/{n_all} 다이)",
            ha="center", fontsize=12, color="#092958", fontweight="bold")


def legend_handles():
    return [Patch(color=COLORS[k], label=LABELS[k]) for k in COLORS]
