"""작업 16번 — 고도화 전후 비교 그림 · 수치

실행:  python -m simulation.compare [출력 폴더]      (기본 simulation/compare/results, 약 1분)

'전'  = 중간고사 발표 수치 (발표 18 · 22 · 23 · 24쪽) 와, 같은 설계 구조를 기말 디지털 트윈에서 다시 돌린 값
'후'  = 기말: 디지털 트윈 + SIL 펌웨어 + HW 인터록 + 시퀀서 폐루프 결과

출력
  CMP_01_control_safety.png   온도 루프 · 통신 지연 · 히터 폭주 보호 계층
  CMP_02_full_cycle.png  시퀀서가 실제로 돌린 공정 1 사이클 (중간고사는 흐름도만 있었음)
  compare_results.json        보고서 · README 표에 쓰는 수치
"""
import json
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from software.control.loops import LEGACY_TEMP_LOOP  # noqa: E402
from software.yield_sim.plot import use_korean_font  # noqa: E402
from simulation.digital_twin.scenarios import run_temperature_profile  # noqa: E402
from simulation.sil.scenarios import run_delay_sweep, run_runaway_layers  # noqa: E402

BEFORE = "#E07A3F"     # 중간고사 (전)
AFTER = "#16A6C2"      # 기말 (후)
AFTER2 = "#2F6DB5"
INK = "#2B3440"
MUTED = "#8A96A3"
GRID = "#E3E8EE"

# 중간고사 발표 24쪽 (노트 포함) — 통신 지연별 하중 오버슈트 [N], 13 ms 불안정
MID_DELAY_MS = [2, 5, 8, 12]
MID_DELAY_OS = [0.3, 0.3, 0.4, 3.0]
MID_TEMP_OS_C = 2.8          # 24쪽: 모델 피드포워드 + PID 오버슈트


def _style(ax):
    ax.grid(color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.tick_params(colors=INK, labelsize=8.5)


def control_and_safety(out: Path, res: dict):
    fig, axs = plt.subplots(1, 3, figsize=(16, 4.8), dpi=140)

    # (a) 온도 루프 — 중간 구조를 트윈(열전대 지연 0.3 s 포함)에서 재현 vs 기말 개선
    ax = axs[0]
    old = run_temperature_profile(250.0, duration_s=30.0, loop_cfg=LEGACY_TEMP_LOOP)
    new = run_temperature_profile(250.0, duration_s=30.0)
    res["temp"] = {"midterm_claim_overshoot_c": MID_TEMP_OS_C,
                   "midterm_structure_in_twin_overshoot_c": round(old.overshoot(), 2),
                   "final_overshoot_c": round(new.overshoot(), 2),
                   "final_hold_band_c": round(new.hold_band(20.0), 2)}
    ax.plot(old.t_s, old.y, color=BEFORE, lw=2, ls="--")
    ax.plot(new.t_s, new.y, color=AFTER, lw=2)
    ax.axhline(250, color=MUTED, lw=0.8, ls=":")
    i = int(np.argmax(old.y))
    ax.annotate(f"중간 구조 (램프 + FF + PID)\n오버슈트 {old.overshoot():.1f} °C",
                (old.t_s[i], old.y[i]), (old.t_s[i] + 4, old.y[i] + 1), fontsize=8.5, color=INK,
                arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8))
    ax.text(16, 244.5, f"기말 (+ 궤적 감속 · 지연 보정)\n오버슈트 {new.overshoot():.1f} °C · 유지 ±{new.hold_band(20.0):.2f} °C",
            fontsize=8.5, color=INK)
    ax.set(xlabel="시간 [s]", ylabel="툴 온도 [°C]", ylim=(200, 278), xlim=(0, 30))
    ax.set_title("① 온도 루프 (250 °C)\n중간 발표 2.8 °C → 트윈 재현 시 21 °C → 개선", fontsize=10, color=INK, loc="left")
    _style(ax)

    # (b) 통신 지연 — 중간 발표 수치 vs 기말 SIL (보호 없음 / 지연 감시)
    ax = axs[1]
    off = run_delay_sweep(guard=False)
    on = run_delay_sweep(guard=True)
    d = [r["delay_ms"] for r in off]
    os_off = [max(r["force_overshoot_n"], 1e-3) for r in off]
    res["delay"] = {"midterm": dict(zip(MID_DELAY_MS, MID_DELAY_OS)), "midterm_unstable_ms": 13,
                    "sil_guard_off": {r["delay_ms"]: {"overshoot_n": round(r["force_overshoot_n"], 3),
                                                      "diverged": r["diverged"]} for r in off},
                    "sil_guard_on": {r["delay_ms"]: {"alarms": sorted(r["alarms"]), "stopped": r["stopped"]} for r in on},
                    "policy": "8 ms 경고 A901 · 11 ms 가압 거부 A902"}
    ax.axvspan(11, 14.6, color="#F4D9CC", alpha=0.6, lw=0)
    ax.axvline(8, color=MUTED, lw=0.8, ls=":")
    ax.text(8.15, 60, "8 ms\n경고 A901", fontsize=8, color=INK, va="top")
    ax.text(11.15, 60, "11 ms 이상\n가압 거부 A902\n(기말 펌웨어)", fontsize=8, color=INK, va="top")
    ax.plot(MID_DELAY_MS, MID_DELAY_OS, color=BEFORE, lw=2, ls="--", marker="o", ms=7)
    ax.plot([13], [MID_DELAY_OS[-1] * 1.6], marker="x", color=BEFORE, ms=10, mew=2.2)
    ax.text(14.5, 1.7, "× 중간: 13 ms 불안정", fontsize=8, color=INK, ha="right")
    ax.plot(d, os_off, color=AFTER2, lw=2, marker="s", ms=6)
    ax.text(2.2, 0.06, "기말 SIL (지연 감시 끈 상태)", fontsize=8.5, color=INK)
    ax.text(2.2, 0.75, "중간 발표 수치", fontsize=8.5, color=INK)
    ax.set_yscale("log")
    ax.set(xlabel="통신 지연 (센서 + 명령) [ms]", ylabel="하중 오버슈트 [N] (로그)", xlim=(1.5, 14.6), ylim=(0.01, 80))
    ax.set_title("② 하중 루프 통신 지연 (44 N 계단)\n'몇 ms까지 안정' → '8 ms 경고 · 11 ms 거부' 운용 규칙",
                 fontsize=10, color=INK, loc="left")
    _style(ax)

    # (c) 히터 폭주 — 중간 안전 회로(서모스탯 직렬) vs 기말 3계층
    ax = axs[2]
    layers = run_runaway_layers()
    names = ["중간: 서모스탯만 (430 °C 바이메탈)", "기말: + TC2 한계 제어기 (HW SR2)", "기말: + 펌웨어 히터 감시 A010 (SW)"]
    cols = [BEFORE, AFTER2, AFTER]
    styles = ["--", "-", "-"]
    res["runaway"] = []
    for L, nm, c, ls in zip(layers, names, cols, styles):
        ax.plot(L["_t"], L["_th"], color=c, lw=2, ls=ls)
        k = int(np.argmax(L["_th"]))
        ax.text(L["_t"][k] + 0.8, L["_th"][k] + 24, f"{L['heater_peak_c']:.0f} °C", fontsize=9, color=INK, va="center")
        res["runaway"].append({"layer": nm, "heater_peak_c": round(L["heater_peak_c"], 1),
                               "tool_peak_c": round(L["tool_peak_c"], 1), "alarms": sorted(L["alarms"])})
    ax.axvline(10, color=MUTED, lw=0.8, ls=":")
    ax.text(10.3, 90, "MOSFET 단락 주입", fontsize=8, color=INK)
    for y, nm, c, ls in zip((800, 755, 710), names, cols, styles):
        ax.plot([0.6, 2.4], [y, y], color=c, lw=2, ls=ls)
        ax.text(2.8, y, nm, fontsize=8, color=INK, va="center")
    ax.set(xlabel="시간 [s]", ylabel="히터 온도 [°C]", xlim=(0, 40), ylim=(50, 830))
    ax.set_title("③ 히터 폭주 시 최고 온도 (SIL)\n보호 계층 1개 → 3개", fontsize=10, color=INK, loc="left")
    _style(ax)

    fig.tight_layout()
    fig.savefig(out / "CMP_01_control_safety.png", facecolor="white")
    plt.close(fig)


def full_cycle(out: Path, res: dict):
    from software.control.aligner import SimAligner
    from software.control.recipe import Cmd, Recipe
    from software.control.runtime import ProcessRuntime
    from software.control.sequencer import ProcessSequencer, Step
    from software.firmware_sil.backend import SilBackend
    from software.yield_sim import predict

    rec = Recipe(name="compare", bond_time_min=2.0)
    seq = ProcessSequencer(rec, aligner=SimAligner(seed=1), yield_fn=lambda r: predict(r, n_wafers=50))
    rt = ProcessRuntime(SilBackend(seed=0), seq)
    rt.command(Cmd.START)
    T, TT, TC, F, P, ST = [], [], [], [], [], []
    while rt.seq.step not in (Step.DONE, Step.FAULT) and rt.t_s < 1200:
        rt.run_for(0.1)
        s = rt.state()
        T.append(rt.t_s); TT.append(s.t_tool_c); TC.append(s.t_chuck_c); F.append(s.force_n)
        P.append(s.p_chamber_torr); ST.append(s.step)
    T = np.array(T)
    spans = []
    for i, st in enumerate(ST):
        if not spans or spans[-1][0] != st:
            spans.append([st, T[i], T[i]])
        spans[-1][2] = T[i]
    res["cycle"] = {"result": rt.seq.step.value, "total_s": round(float(T[-1]), 1),
                    "steps_s": {s: round(float(b - a), 1) for s, a, b in spans},
                    "alarms": [a["code"] for a in rt.seq.alarms.visible()],
                    "align_ok": bool(rt.seq.align_result and rt.seq.align_result.get("ok")),
                    "yield_pred_this_run": rt.seq.yield_result and round(rt.seq.yield_result["yield"], 3),
                    "yield_pred_standard_30min": round(predict(Recipe(), n_wafers=100)["yield"], 3),
                    "note": "본딩 유지 2 min 으로 단축해 그림 (표준 30 min 은 HMI 빨리감기로 같은 흐름). "
                            "2 min 은 Liu 모델상 접합 면적이 부족해 이 실행의 예측 수율은 낮다"}

    label = {"LOADLOCK_PURGE": "퍼지", "REDUCTION": "환원", "ALIGN": "정렬", "TACK": "가접합",
             "PUMPDOWN": "배기", "BOND": "본딩", "COOL": "냉각", "UNLOAD": "언로드", "DONE": "완료"}
    fig, axs = plt.subplots(3, 1, figsize=(14, 7.2), dpi=140, sharex=True,
                            gridspec_kw=dict(height_ratios=[1.3, 1, 1]))
    for ax in axs:
        for j, (st, a, b) in enumerate(spans):
            if j % 2 == 0:
                ax.axvspan(a, b, color="#F2F5F8", lw=0)
        _style(ax)
    for st, a, b in spans:
        if b - a > 8 and st in label:
            axs[0].text((a + b) / 2, 268, label[st], ha="center", fontsize=8.5, color=INK)
    axs[0].plot(T, TT, color=AFTER, lw=2)
    axs[0].plot(T, TC, color=AFTER2, lw=1.6, ls="--")
    axs[0].text(T[-1] * 0.985, TT[-1] + 12, "툴", fontsize=8.5, color=INK, ha="right")
    axs[0].text(T[-1] * 0.985, TC[-1] - 26, "척", fontsize=8.5, color=INK, ha="right")
    axs[0].set(ylabel="온도 [°C]", ylim=(0, 285))
    axs[1].plot(T, F, color=AFTER, lw=2)
    axs[1].set(ylabel="하중 [N]", ylim=(-2, 50))
    axs[2].plot(T, P, color=AFTER2, lw=2)
    axs[2].set_yscale("log")
    axs[2].axhline(1e-3, color=MUTED, lw=0.8, ls=":")
    axs[2].text(T[0] + 2, 1.3e-3, r"$10^{-3}$ Torr", fontsize=8, color=INK)
    axs[2].set(ylabel="챔버 압력 [Torr]", xlabel="모의 시간 [s]", xlim=(0, T[-1]))
    c = res["cycle"]
    axs[0].set_title(f"기말: 시퀀서 + SIL 펌웨어 + HW 인터록 + 디지털 트윈이 돌린 공정 1 사이클 — "
                     f"{c['result']} · {c['total_s']:.0f} s · 알람 {len(c['alarms'])}건 · 정렬 {'통과' if c['align_ok'] else '실패'}"
                     f"  (본딩 유지는 표준 30 min 대신 2 min으로 단축)", fontsize=10, color=INK, loc="left")
    fig.tight_layout()
    fig.savefig(out / "CMP_02_full_cycle.png", facecolor="white")
    plt.close(fig)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    out = Path(argv[0]) if argv else Path(__file__).resolve().parent / "results"
    out.mkdir(parents=True, exist_ok=True)
    use_korean_font()
    t0 = time.time()
    res = {}
    control_and_safety(out, res)
    full_cycle(out, res)
    res["wall_time_s"] = round(time.time() - t0, 1)
    (out / "compare_results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    t, c = res["temp"], res["cycle"]
    print(f"온도 오버슈트: 중간 발표 {t['midterm_claim_overshoot_c']} °C / 트윈 재현 {t['midterm_structure_in_twin_overshoot_c']} °C"
          f" → 기말 {t['final_overshoot_c']} °C (유지 ±{t['final_hold_band_c']} °C)")
    print("히터 폭주 최고: " + " → ".join(f"{r['heater_peak_c']:.0f} °C" for r in res["runaway"]))
    print(f"공정 1 사이클: {c['result']} {c['total_s']} s, 알람 {c['alarms']}, 정렬 {c['align_ok']}, 표준 레시피 예측 수율 {c['yield_pred_standard_30min']}")
    print(f"단계별 [s]: {c['steps_s']}")
    print(f"저장: {out}  ({res['wall_time_s']} s)")


if __name__ == "__main__":
    main()
