"""발표용 그림: SIL 구성도 + 본딩 사이클 요약 (SIL_00_overview.png).  python -m simulation.sil.overview_fig [출력폴더]"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

from software.yield_sim.plot import use_korean_font  # noqa: E402

from . import scenarios as S  # noqa: E402


def box(ax, x, y, w, h, title, sub, fc, ec):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012,rounding_size=0.03", fc=fc, ec=ec, lw=1.4))
    ax.text(x + w / 2, y + h * 0.66, title, ha="center", va="center", fontsize=10.5, weight="bold", color="#1E2761")
    ax.text(x + w / 2, y + h * 0.3, sub, ha="center", va="center", fontsize=8, color="#33475B", linespacing=1.35)


def arrow(ax, a, b, label=None, color="#5B6B7B", off=(0, 0.035), rad=0.0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=12, lw=1.3, color=color, connectionstyle=f"arc3,rad={rad}"))
    if label:
        ax.text((a[0] + b[0]) / 2 + off[0], (a[1] + b[1]) / 2 + off[1], label, ha="center", fontsize=7.6, color=color)


def main(out_dir="sil_out"):
    use_korean_font()
    r, m = S.run_bond_cycle()
    L, t = r.log, r.log["t"]
    fig = plt.figure(figsize=(13, 5.15), dpi=150)
    ax = fig.add_axes([0.0, 0.0, 0.5, 1.0])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0.03, 0.95, "① SIL 구성 (1 ms 틱 · 작업 13 · 14)", fontsize=11, weight="bold", color="#1E2761")
    box(ax, 0.03, 0.62, 0.30, 0.22, "SIL 펌웨어", "하중 · 위치 1 ms (I-P)\n툴 · 척 온도 10 ms (FF+PID)\n감시 5종 (A003·A005·A008·A010·A90x)", "#E6F4F8", "#16A6C2")
    box(ax, 0.40, 0.62, 0.22, 0.22, "통신 지연", "센서 40 % · 명령 60 %\n기본 5 ms (시험 2–14 ms)\n왕복 = seq − echo", "#F3F5F8", "#9AA7B4")
    box(ax, 0.69, 0.62, 0.28, 0.22, "HW 인터록 회로", "SR1 정지군 · SR2 가열 차단군\n지연 없음 · 참값으로 판단\nhw_interlock.py", "#FCEFE6", "#E07A3F")
    box(ax, 0.40, 0.18, 0.57, 0.24, "디지털 트윈 플랜트", "2-노드 열 · 척 · 하중축 (최인수 모델) + 센서 잡음 · 분해능\n배기 곡선 · 냉각수 · 도어 2 · 바이메탈 · 고장 8종 주입\nplant.step(dt_s=0.001, act)", "#EEF1FA", "#2F6DB5")
    box(ax, 0.03, 0.18, 0.30, 0.24, "설정값 (시퀀서 대신 시간표)", "IDLE → TEMP_ONLY → POSITION\n→ FORCE_CTRL 44 N → 후퇴 · N2 냉각", "#F3F5F8", "#9AA7B4")
    arrow(ax, (0.33, 0.75), (0.40, 0.75), "명령")
    arrow(ax, (0.62, 0.75), (0.69, 0.75), "지연된 명령")
    arrow(ax, (0.83, 0.62), (0.83, 0.42), None)
    ax.text(0.845, 0.52, "차단된 출력\n(히터 · STO · 가스)", fontsize=7.6, color="#E07A3F", va="center")
    arrow(ax, (0.55, 0.42), (0.55, 0.62), None, color="#2F6DB5")
    ax.text(0.565, 0.52, "센서", fontsize=7.6, color="#2F6DB5", va="center")
    arrow(ax, (0.40, 0.66), (0.33, 0.66), None, color="#2F6DB5")
    ax.text(0.365, 0.6, "지연된 센서\n+ SR 상태", fontsize=7.2, color="#2F6DB5", ha="center", va="top")
    arrow(ax, (0.18, 0.42), (0.18, 0.62), None)
    ax.text(0.03, 0.06, f"75 s 모의 → 하중 루프 {r.loop_calls['force']:,}회 · 온도 루프 {r.loop_calls['temp']:,}회 (1 ms / 10 ms)",
            fontsize=9, color="#33475B")

    a1 = fig.add_axes([0.56, 0.56, 0.385, 0.36])
    a1.plot(t, L["t_tool"], color="#E07A3F", lw=1.5, label="툴")
    a1.plot(t, L["t_chuck"], color="#2F6DB5", lw=1.1, label="척")
    a1.axhline(250, color="#9AA7B4", lw=0.7, ls="--")
    a1.set(ylabel="온도 [°C]", xlim=(0, 50))
    a1.set_title("② 정상 본딩 사이클 (지연 5 ms · 잡음 포함)", fontsize=11, weight="bold", color="#1E2761", loc="left")
    a1.legend(fontsize=8, loc="upper right")
    a1.tick_params(labelbottom=False, labelsize=8)
    a1.text(12.5, 95, f"오버슈트 {m['temp_overshoot_c']:.1f} °C\n유지 ±{m['temp_hold_band_c']:.1f} °C\n250→100 °C {m['cool_250_to_100_s']:.0f} s", fontsize=8.5, color="#E07A3F")
    a2 = fig.add_axes([0.56, 0.11, 0.385, 0.40])
    a2.plot(t, L["force"], color="#16A6C2", lw=1.4, label="하중")
    a2.axhline(44, color="#9AA7B4", lw=0.7, ls="--")
    a2.set(ylabel="하중 [N]", xlabel="시간 [s]", xlim=(0, 50), ylim=(-2, 52))
    a2.tick_params(labelsize=8)
    az = a2.twinx()
    az.plot(t, L["z"], color="#5B6B7B", lw=1.0, ls=":")
    az.set_ylabel("Z [mm] (점선)", fontsize=8, color="#5B6B7B")
    az.tick_params(labelsize=8, colors="#5B6B7B")
    a2.text(31, 18, f"오버슈트 {m['force_overshoot_n']:.2f} N\n유지 ±{m['force_hold_band_n']:.2f} N\n알람 없음", fontsize=8.5, color="#0F7F95")
    for a in (a1, a2):
        a.grid(color="#D5DCE3", lw=0.5)
        for x in (S.T_APPROACH, S.T_FORCE, S.T_COOL):
            a.axvline(x, color="#B8C2CC", lw=0.6)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "SIL_00_overview.png")
    plt.close(fig)


if __name__ == "__main__":
    main(*sys.argv[1:])
