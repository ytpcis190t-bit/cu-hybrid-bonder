"""확인·보고서용 실행:  python -m simulation.digital_twin

하중 루프(지연별, 초기안 비교)와 온도 루프(개선 전후) 결과를 표로 출력하고
control_results.png 로 저장한다.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from software.control.loops import LEGACY_FORCE_LOOP, LEGACY_TEMP_LOOP  # noqa: E402
from software.yield_sim.plot import use_korean_font  # noqa: E402

from .scenarios import (run_cooldown, run_force_step, run_open_loop_heatup,  # noqa: E402
                        run_temperature_profile)


def main():
    use_korean_font()
    print(f"열 모델: 400 °C 승온 {run_open_loop_heatup():.1f} s, 400→100 °C 냉각 {run_cooldown():.1f} s")

    fig, axs = plt.subplots(1, 3, figsize=(15, 4.2), dpi=130)

    ax = axs[0]
    print("\n하중 루프 (1 ms I-P, 44 N 계단)")
    for d_ms, col in [(5, "#16A6C2"), (8, "#2F6DB5"), (12, "#E07A3F")]:
        r = run_force_step(44.0, duration_s=1.0, delay_s=d_ms / 1000)
        print(f"  지연 {d_ms:>2} ms: 오버슈트 {r.overshoot():.2f} N, 유지 ±{r.hold_band(0.5):.2f} N")
        ax.plot(r.t_s * 1000, r.y, color=col, lw=1.4, label=f"I-P 1 ms · 지연 {d_ms} ms")
    ax.axhline(44, color="#9AA7B4", lw=0.8, ls="--")
    ax.set(xlabel="시간 [ms]", ylabel="하중 [N]", title="하중 루프: 지연 여유", ylim=(0, 52))
    ax.legend(fontsize=8, loc="lower right")

    ax = axs[1]
    legacy = run_force_step(44.0, duration_s=0.6, delay_s=0.005, loop_cfg=LEGACY_FORCE_LOOP)
    final = run_force_step(44.0, duration_s=0.6, delay_s=0.005)
    print(f"  초기안 10 ms PI (지연 5 ms): {'불안정 (발진)' if legacy.diverged(5.0) else '안정'}")
    ax.plot(legacy.t_s * 1000, legacy.y, color="#C0392B", lw=1.2, label="초기안: 10 ms PI")
    ax.plot(final.t_s * 1000, final.y, color="#16A6C2", lw=1.6, label="최종: 1 ms I-P")
    ax.axhline(44, color="#9AA7B4", lw=0.8, ls="--")
    ax.set(xlabel="시간 [ms]", ylabel="하중 [N]", title="하중 루프: 초기안 vs 최종 (지연 5 ms)",
           ylim=(-5, 100))
    ax.legend(fontsize=8)

    ax = axs[2]
    old = run_temperature_profile(250.0, duration_s=30.0, loop_cfg=LEGACY_TEMP_LOOP)
    new = run_temperature_profile(250.0, duration_s=30.0)
    print("\n온도 루프 (250 °C)")
    print(f"  개선 전 (램프 + FF + PID): 오버슈트 {old.overshoot():.1f} °C")
    print(f"  개선 후 (+ 궤적 감속, 지연 보정): 오버슈트 {new.overshoot():.1f} °C, "
          f"유지 ±{new.hold_band(20.0):.2f} °C")
    ax.plot(old.t_s, old.y, color="#E07A3F", lw=1.2, label="개선 전")
    ax.plot(new.t_s, new.y, color="#16A6C2", lw=1.6, label="개선 후")
    ax.axhline(250, color="#9AA7B4", lw=0.8, ls="--")
    ax.set(xlabel="시간 [s]", ylabel="툴 온도 [°C]", title="온도 루프: 개선 전후", ylim=(200, 275))
    ax.legend(fontsize=8, loc="lower right")

    for a in axs:
        a.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig("control_results.png", facecolor="white")
    print("\ncontrol_results.png 저장")


if __name__ == "__main__":
    main()
