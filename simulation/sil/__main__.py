"""SIL 4단계 실행:  python -m simulation.sil [출력폴더]

작업 13·14·15번 결과를 한 번에 만든다.
  SIL_00_overview.png        구성도 + 본딩 사이클 요약 (발표용)
  SIL_01_bond_cycle.png      정상 본딩 사이클 (온도·하중·Z)
  SIL_02_delay_sweep.png     통신 지연 2~14 ms, 감시 끔/켬
  SIL_03_fault_matrix.png    고장 주입 9건: 규약 기대 동작 vs SIL 관측
  SIL_04_runaway_layers.png  히터 단락 폭주: 보호 계층별 최고 온도
  sil_results.json           위 수치 전부
"""
import json
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from software.yield_sim.plot import use_korean_font  # noqa: E402

from . import scenarios as S  # noqa: E402

C = {"tool": "#E07A3F", "chuck": "#2F6DB5", "force": "#16A6C2", "z": "#5B6B7B", "bad": "#C0392B", "ok": "#2E9E5B", "grid": "#D5DCE3"}


def _clean(x):
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items() if not str(k).startswith("_")}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return round(float(x), 4)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def fig_bond(r, m, out):
    L = r.log
    t = L["t"]
    fig, axs = plt.subplots(3, 1, figsize=(11, 7.2), dpi=130, sharex=True)
    ax = axs[0]
    ax.plot(t, L["t_tool"], color=C["tool"], lw=1.5, label="툴 (헤드)")
    ax.plot(t, L["t_chuck"], color=C["chuck"], lw=1.2, label="척")
    ax.axhline(250, color="#9AA7B4", lw=0.8, ls="--")
    ax.set(ylabel="온도 [°C]", title=f"SIL 정상 본딩 사이클 (펌웨어 1 ms/10 ms · 왕복 지연 {m['rtt_ms']:.0f} ms · 센서 잡음 포함)")
    ax.legend(fontsize=8, loc="upper right")
    ax = axs[1]
    ax.plot(t, L["force"], color=C["force"], lw=1.4)
    ax.axhline(44, color="#9AA7B4", lw=0.8, ls="--")
    ax.set(ylabel="하중 [N]", ylim=(-2, 50))
    ax.text(0.99, 0.12, f"오버슈트 {m['force_overshoot_n']:.2f} N · 유지 ±{m['force_hold_band_n']:.2f} N",
            transform=ax.transAxes, ha="right", fontsize=9)
    ax = axs[2]
    ax.plot(t, L["z"], color=C["z"], lw=1.4)
    ax.set(ylabel="Z [mm]", xlabel="시간 [s]")
    for a in axs:
        a.grid(color=C["grid"], lw=0.5)
        for x, lab in [(S.T_HEAT, "승온"), (S.T_APPROACH, "접근"), (S.T_FORCE, "가압 44 N"), (S.T_COOL, "후퇴·N2 냉각")]:
            a.axvline(x, color="#B8C2CC", lw=0.7)
            if a is axs[0]:
                a.text(x + 0.3, 30, lab, fontsize=8, color="#5B6B7B")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def fig_delay(off, on, out):
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.3), dpi=130)
    ax = axs[0]
    cols = {5: "#16A6C2", 10: "#2F6DB5", 12: "#E0A43F", 13: "#E07A3F", 14: C["bad"]}
    for row in off:
        if row["delay_ms"] in cols:
            tt = row["_t"]
            c = tt[np.argmax(row["_f"] > 1.0)]
            sel = (tt >= c - 0.05) & (tt <= c + 1.5)
            ax.plot((tt[sel] - c) * 1000, row["_f"][sel], color=cols[row["delay_ms"]], lw=1.2, label=f"{row['delay_ms']} ms")
    ax.axhline(44, color="#9AA7B4", lw=0.8, ls="--")
    ax.set(xlabel="접촉 후 시간 [ms]", ylabel="하중 [N]", title="감시 끔: 지연이 커지면 하중 루프가 흔들림", ylim=(0, 100))
    ax.legend(title="루프 지연 (센서+명령)", fontsize=8)
    ax.grid(color=C["grid"], lw=0.5)
    ax = axs[1]
    d = [r["delay_ms"] for r in off]
    ov = [r["force_overshoot_n"] for r in off]
    bars = ax.bar(range(len(d)), ov, color=[C["ok"] if o < 1 else ("#E0A43F" if o < 10 else C["bad"]) for o in ov])
    ax.set_xlabel("루프 지연 (센서+명령)")
    ax.set_yscale("log")
    ax.set_ylim(0.01, 200)
    ax.set_xticks(range(len(d)), [f"{x} ms" for x in d])
    ax.set(ylabel="하중 오버슈트 [N] (로그)", title="감시 켬: 왕복 >8 ms 경고(A901), >11 ms 가압 거부(A902)")
    for i, r in enumerate(on):
        a = r["alarms"]
        lab = "A902 정지" if "A902" in a else ("A901 경고" if "A901" in a else "정상")
        ax.text(i, ov[i] * 1.4, lab, ha="center", fontsize=8, color=C["bad"] if "A902" in a else "#333")
    ax.grid(axis="y", color=C["grid"], lw=0.5)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def fig_faults(rows, out):
    fig, ax = plt.subplots(figsize=(13, 3.9), dpi=130)
    ax.axis("off")
    head = ["고장 주입", "담당 계층", "기대 알람", "관측 알람", "히터 차단", "STO", "가스 차단", "기타 확인", "판정"]
    cells = []
    for r in rows:
        e, o = r["expected"], r["observed"]
        h = f"{o['heater_off_by']} {o['heater_off_ms']:.0f} ms" if o["heater_off"] else "유지"
        s = f"{o['sto_ms']:.0f} ms" if o["sto"] else "—"
        extra = []
        if "retreat" in r["checks"]:
            extra.append(f"후퇴 {o['z_change_mm']:+.1f} mm")
        if "z_kept" in r["checks"]:
            extra.append(f"하중 유지 {o['force_end_n']:.0f} N")
        if "z_stop" in r["checks"]:
            extra.append(f"Z {o['z_end_mm']:.1f} mm 정지")
        if r["fault"] == "overload":
            extra.append(f"최대 {o['force_peak_n']:.0f} N")
        if r["fault"] == "heater_short":
            extra.append(f"툴 최고 {o['t_tool_peak_c']:.0f} °C")
        cells.append([r["name"], e["layer"], e["alarm"], ", ".join(o["alarms"]) or "—", h, s,
                      "차단" if o["gas_off"] else "유지", " · ".join(extra), "일치" if r["pass"] else "불일치"])
    tb = ax.table(cellText=cells, colLabels=head, loc="center", cellLoc="center",
                  colWidths=[0.17, 0.12, 0.07, 0.08, 0.1, 0.07, 0.07, 0.2, 0.06])
    tb.auto_set_font_size(False)
    tb.set_fontsize(8.5)
    tb.scale(1, 1.55)
    for (i, j), c in tb.get_celld().items():
        c.set_edgecolor("#C9D2DB")
        if i == 0:
            c.set_facecolor("#1E2761")
            c.get_text().set_color("white")
        elif j == 8:
            c.set_facecolor("#DFF3E6" if rows[i - 1]["pass"] else "#F8DCD8")
    ax.set_title("작업 15 · SW 인터록 ↔ HW 인터록 회로 교차 확인 (SIL 고장 주입, 주입 후 6 s 관찰)", fontsize=11, pad=6)
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)


def fig_runaway(rows, out):
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=130)
    cols = [C["bad"], "#E0A43F", C["ok"]]
    for r, c in zip(rows, cols):
        ax.plot(r["_t"], r["_th"], color=c, lw=1.5, label=f"{r['layer']} → 최고 {r['heater_peak_c']:.0f} °C")
    ax.axvline(10, color="#9AA7B4", lw=0.8, ls="--")
    ax.text(10.3, 20, "히터 MOSFET 단락 주입", fontsize=8, color="#5B6B7B")
    ax.axhline(430, color="#9AA7B4", lw=0.7, ls=":")
    ax.text(39.5, 437, "TC2 한계 430 °C", fontsize=8, ha="right", color="#5B6B7B")
    ax.set(xlabel="시간 [s]", ylabel="히터 블록 온도 [°C]", title="SIL: 히터 폭주 시 보호 계층 (펌웨어 + HW 인터록 + 플랜트 폐루프)")
    ax.legend(fontsize=8, loc="upper left", bbox_to_anchor=(0.005, 0.995))
    ax.grid(color=C["grid"], lw=0.5)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def main(out_dir="sil_out"):
    use_korean_font()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    r, m = S.run_bond_cycle()
    print(f"[13·14] 본딩 사이클: 249 °C 도달 {m['t_reach_249c_s']:.1f} s, 온도 오버슈트 {m['temp_overshoot_c']:.2f} °C, "
          f"유지 ±{m['temp_hold_band_c']:.2f} °C, 하중 유지 ±{m['force_hold_band_n']:.3f} N, 냉각 250→100 °C {m['cool_250_to_100_s']:.1f} s, 알람 {m['alarms'] or '없음'}")
    fig_bond(r, m, out / "SIL_01_bond_cycle.png")
    fw = getattr(r, "loop_calls", {})
    print(f"      루프 호출 수 ({S.T_COOL + 48:.0f} s 모의): 하중 {fw.get('force')}회 · 온도 {fw.get('temp')}회")

    off = S.run_delay_sweep(guard=False)
    on = S.run_delay_sweep(guard=True)
    print("[14] 통신 지연 (센서+명령 합계):")
    for a, b in zip(off, on):
        print(f"  {a['delay_ms']:>2} ms  감시 끔: 오버슈트 {a['force_overshoot_n']:.2f} N, 유지 ±{a['force_hold_band_n']:.2f} N"
              f"  | 감시 켬: {', '.join(b['alarms']) or '알람 없음'}{' → 가압 거부' if b['stopped'] else ''}")
    fig_delay(off, on, out / "SIL_02_delay_sweep.png")

    faults = S.run_fault_matrix()
    print("[15] 고장 주입 교차 확인:")
    for f in faults:
        print(f"  {'일치' if f['pass'] else '불일치'}  {f['name']}: 알람 {list(f['observed']['alarms'])}, HW {list(f['observed']['hw_trips'])}")
    fig_faults(faults, out / "SIL_03_fault_matrix.png")

    run = S.run_runaway_layers()
    print("[15] 히터 폭주 보호 계층: " + " / ".join(f"{x['layer']} 히터 {x['heater_peak_c']:.0f} °C" for x in run))
    fig_runaway(run, out / "SIL_04_runaway_layers.png")

    from .overview_fig import main as overview
    overview(out_dir)                                   # 발표용 SIL_00_overview.png

    res = {"bond_cycle": m, "delay_sweep": {"guard_off": off, "guard_on": on}, "fault_matrix": faults,
           "runaway_layers": run, "fault_pass": f"{sum(f['pass'] for f in faults)}/{len(faults)}",
           "wall_time_s": round(time.time() - t0, 1), "firmware_loop_calls": fw}
    (out / "sil_results.json").write_text(json.dumps(_clean(res), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"결과 {res['fault_pass']} 일치 · {out}/ 에 그림 4장 + sil_results.json · {res['wall_time_s']} s")


if __name__ == "__main__":
    main(*sys.argv[1:])
