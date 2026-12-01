"""데모·확인용 실행:  python -m software.yield_sim

데모 시나리오 3개의 수율을 출력하고 웨이퍼 맵을 wafermaps.png 로 저장한다.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .api import predict  # noqa: E402
from .plot import draw_wafer_map, legend_handles, use_korean_font  # noqa: E402

SCENARIOS = [
    ("정상 (Rq 2.5 nm)", {"rq_nm": 2.5}),
    ("불량 유도: Rq 4.0 nm", {"rq_nm": 4.0}),
    ("불량 유도: 툴–척 ΔT 20 K", {"rq_nm": 2.5, "delta_t_tool_chuck_k": 20}),
]


def main():
    use_korean_font()
    fig, axs = plt.subplots(1, len(SCENARIOS), figsize=(12, 4.6), dpi=150)
    print(f"{'시나리오':<28}{'수율':>8}{'95% 구간':>18}{'계면온도':>10}")
    for ax, (name, recipe) in zip(axs, SCENARIOS):
        r = predict(recipe)
        lo, hi = r["yield_ci95"]
        print(f"{name:<28}{r['yield'] * 100:>7.1f}%{lo * 100:>9.1f}–{hi * 100:.1f}%"
              f"{r['interface_temp_c']:>9.0f}°C")
        draw_wafer_map(ax, r, title=name)
    fig.legend(handles=legend_handles(), loc="lower center", ncol=3, frameon=False)
    plt.subplots_adjust(bottom=0.16, top=0.9, wspace=0.05)
    plt.savefig("wafermaps.png", facecolor="white")
    print("wafermaps.png 저장")


if __name__ == "__main__":
    main()
