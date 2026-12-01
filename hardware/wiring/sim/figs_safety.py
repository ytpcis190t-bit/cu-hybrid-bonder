"""안전 · 배선 그림: SAF_01 과열 폭주, SAF_02 비상정지 타이밍, WIR_01 전장 블록도, WIR_02 안전 회로"""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle

FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
fm.fontManager.addfont(FONT)
fm.fontManager.addfont("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc")
FAM = fm.FontProperties(fname=FONT).get_name()
plt.rcParams.update({"font.family": FAM, "axes.unicode_minus": False, "mathtext.fontset": "custom",
                     "mathtext.rm": FAM})
NAVY, TEAL, RED, ORG, GRY, INK = "#092958", "#16A6C2", "#B0362B", "#D9822B", "#8A93A2", "#18324C"
OUT = os.path.dirname(os.path.abspath(__file__))          # 시뮬레이션 결과 · SAF 그림
WIR = os.path.join(OUT, "..")                              # 배선도 (hardware/wiring/)
S = json.load(open(os.path.join(OUT, "safety.json")))


def clean(ax):
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(alpha=0.3)


def saf01(path):
    fig, ax = plt.subplots(figsize=(19.2, 10.8), dpi=100)
    cfg = [("bimetal", "바이메탈 서모스탯만 (τ 6 s)", RED, "--"),
           ("limiter", "+ 열전대 한계 제어기 430 °C (하드와이어)", ORG, "-"),
           ("all", "+ 제어기 감시 (명령 0인데 +30 K)", NAVY, "-")]
    for k, lab, c, ls in cfg:
        r = S[k]
        t = np.array(r["t"]); Th = np.array(r["Th"])
        ax.plot(t, Th, color=c, lw=3.2, ls=ls, label=f"{lab}  →  최고 {r['peak_h']:.0f} °C")
        i = int(np.argmax(Th))
        ax.annotate(f"{r['peak_h']:.0f} °C", (t[i], Th[i]), (t[i] + 0.8, Th[i] + 22), fontsize=17, color=c,
                    fontweight="bold")
    ax.axhline(430, color=GRY, lw=1.5, ls=":")
    ax.text(30.5, 437, "하드와이어 차단 430 °C", fontsize=15, color="#555")
    ax.axhline(250, color=GRY, lw=1.2, ls=":")
    ax.text(30.5, 257, "접합 레시피 250 °C", fontsize=15, color="#555")
    ax.axvline(10, color="#999", lw=1.2)
    ax.text(10.2, 760, "t = 10 s  AlN 구동 MOSFET 단락\n(명령과 무관하게 1 kW)", fontsize=15, color="#333", va="top")
    ax.set_xlim(0, 40); ax.set_ylim(0, 780)
    ax.set_xlabel("시간 (s)", fontsize=17); ax.set_ylabel("AlN 히터 온도 (°C)", fontsize=17)
    ax.tick_params(labelsize=14)
    ax.legend(fontsize=16, loc="upper right", frameon=False)
    clean(ax)
    ax.set_title("1 kW 펄스 히터는 110 K/s 로 오른다  ·  바이메탈 단독 차단은 280 K 넘게 늦다",
                 fontsize=21, loc="left", color=NAVY, fontweight="bold")
    fig.text(0.07, 0.015, f"모델: 중간 제출본 18쪽 2-노드 열모델 (AlN 9 J/K · 툴 6 J/K · MACOR 0.088 W/K · 복사 ε 0.5), "
             f"히터–툴 전도도 {S['G_ht']:.2f} W/K는 '1 kW → 400 °C 6.5 s'로 역산 · 열전대 지연 0.3 s · "
             "한계 제어기 0.10 s + 안전 릴레이 20 ms + 접촉기 15 ms (가정)", fontsize=12.5, color="#555")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, facecolor="white"); plt.close(fig)


def saf02(path):
    fig, ax = plt.subplots(figsize=(19.2, 7.2), dpi=100)
    rows = [("비상정지 입력 (2채널)", 0, None), ("안전 릴레이 출력", 20, None), ("서보 STO · 토크 차단", 24, None),
            ("K1 · K2 (히터 전원 이중 차단)", 35, None), ("AlN 히터 전력", 35, "pw"), ("신호등 적색 · 부저", 30, None)]
    n = len(rows)
    for i, (lab, t_off, kind) in enumerate(rows):
        y = n - i
        ax.text(-3, y, lab, ha="right", va="center", fontsize=16, color=INK)
        if i == 0:
            xs, ys = [-40, 0, 0, 100], [y + 0.3, y + 0.3, y - 0.3, y - 0.3]
            col = RED
        elif i == 5:
            xs, ys = [-40, t_off, t_off, 100], [y - 0.3, y - 0.3, y + 0.3, y + 0.3]
            col = RED
        elif kind == "pw":
            xs = [-40, t_off, t_off, 100]; ys = [y + 0.3, y + 0.3, y - 0.3, y - 0.3]
            col = ORG
        else:
            xs, ys = [-40, t_off, t_off, 100], [y + 0.3, y + 0.3, y - 0.3, y - 0.3]
            col = NAVY
        ax.plot(xs, ys, color=col, lw=3)
        if i > 0:
            ax.annotate(f"{t_off} ms", (t_off, y + 0.38), fontsize=14, color=col, ha="left")
            ax.plot([t_off, t_off], [0.3, n + 0.5], color="#ccc", lw=0.8, ls=":")
    ax.set_xlim(-40, 100); ax.set_ylim(0.3, n + 0.8)
    ax.set_yticks([]); ax.set_xlabel("비상정지 입력 후 시간 (ms)", fontsize=16)
    ax.tick_params(labelsize=13)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.set_title("비상정지 후 35 ms 안에 히터 전원과 Z축 토크가 모두 끊긴다 (가정 응답 시간)",
                 fontsize=20, loc="left", color=NAVY, fontweight="bold")
    fig.subplots_adjust(left=0.27, right=0.97, top=0.88, bottom=0.14)
    fig.savefig(path, facecolor="white"); plt.close(fig)


def box(ax, x, y, w, h, title, lines=(), fc="#EAF3F8", ec=NAVY, tc=NAVY, fs=15, lfs=12.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=12", fc=fc, ec=ec, lw=1.8))
    ax.text(x + 14, y + h - 22, title, fontsize=fs, color=tc, fontweight="bold", va="center")
    for k, l in enumerate(lines):
        ax.text(x + 14, y + h - 50 - k * 24, l, fontsize=lfs, color=INK, va="center")


def wire(ax, pts, col=INK, lw=2.0, ls="-", arrow=True, label=None, lx=None, ly=None, lc=None):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=col, lw=lw, ls=ls, solid_capstyle="round")
    if arrow:
        ax.annotate("", pts[-1], pts[-2], arrowprops=dict(arrowstyle="-|>", color=col, lw=lw, mutation_scale=18))
    if label:
        ax.text(lx, ly, label, fontsize=11.5, color=lc or col, ha="center", va="center",
                bbox=dict(fc="white", ec="none", pad=1.5))


def canvas():
    fig = plt.figure(figsize=(19.2, 10.8), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1920); ax.set_ylim(0, 1080); ax.axis("off")
    return fig, ax


def wir01(path):
    fig, ax = canvas()
    ax.text(40, 1040, "Rev.B 전장 블록도 · 전원 분배와 신호 흐름", fontsize=24, color=NAVY, fontweight="bold", va="center")
    # 전원
    box(ax, 40, 760, 300, 230, "주전원 AC 220 V", ["누전차단기 30 mA (S9)", "주 스위치 · 퓨즈", "노이즈 필터"], fc="#FBEEE0", ec=ORG, tc="#8a4b12")
    box(ax, 420, 880, 330, 110, "SMPS 24 V DC 10 A", ["제어 · 센서 · 안전 회로 전원"])
    box(ax, 420, 740, 330, 110, "설정형 안전 릴레이", ["기능 그룹 SR1 정지 · SR2 가열 차단", "2채널 · 수동 리셋 (PL d · Cat.3)"], fc="#FBE4E1", ec=RED, tc=RED)
    box(ax, 830, 880, 330, 110, "K1 · K2 접촉기 (직렬)", ["히터 전원 이중 차단 (가스 밸브는 Q3)"], fc="#FBE4E1", ec=RED, tc=RED)
    box(ax, 1240, 920, 300, 90, "48 V DC 전원 1.2 kW", [])
    box(ax, 1240, 810, 300, 90, "MOSFET PWM 10 ms", [])
    box(ax, 1600, 860, 280, 130, "AlN 펄스 히터 1 kW", ["열전대 TC1 (제어)", "TC2 (한계 제어기)"], fc="#FFF4E5", ec=ORG, tc="#8a4b12")
    box(ax, 1240, 712, 300, 70, "SSR · 척 시스 히터", [])
    box(ax, 1600, 690, 280, 140, "서보 드라이브 200 W", ["EtherCAT · STO 2채널", "브레이크 (SBC)"], fc="#EAF3F8")
    # 제어
    box(ax, 40, 360, 360, 320, "PC (HMI · 비전)", ["레시피 · 실시간 그래프 · 알람", "NCC + 아핀 보정", "USB3 카메라 × 2 (2시야)", "디지털 트윈 모드 전환", "이벤트 로그 · 내보내기"])
    box(ax, 520, 360, 420, 320, "실시간 제어기 (1 kHz)", ["하중 루프 I-P 1 ms", "온도 루프 FF + PID 10 ms", "공정 시퀀서 (상태기계)", "SW 인터록 · 감시", "EtherCAT 마스터"])
    box(ax, 1060, 360, 400, 320, "센서 · 입력", ["로드셀 100 N · 24-bit 4 kSPS", "열전대 × 3 (TC1/TC2/척)", "진공 게이지 · H$_2$ 가스 감지기", "냉각수 유량 스위치", "카메라 격납 센서 (신규)", "도어 × 2 · 비상정지 × 2 → SR1 직결"])
    box(ax, 1560, 360, 320, 290, "구동 · 출력", ["Z축 서보 (EtherCAT)", "XY · θ 스테이지", "MFC N$_2$/H$_2$ 4 %", "게이트 밸브 · 펌프", "신호등 3색 · 부저"])
    # 선
    wire(ax, [(340, 935), (420, 935)], ORG)
    wire(ax, [(340, 800), (380, 800), (380, 795), (420, 795)], ORG)
    wire(ax, [(750, 935), (830, 935)], ORG)
    wire(ax, [(1160, 960), (1240, 960)], ORG)
    wire(ax, [(1160, 910), (1200, 910), (1200, 747), (1240, 747)], ORG)
    wire(ax, [(1390, 920), (1390, 900)], ORG)
    wire(ax, [(1540, 855), (1600, 900)], ORG)
    wire(ax, [(750, 795), (790, 795), (790, 900), (830, 900)], RED, label="K1·K2 코일 · Q3", lx=790, ly=845)
    wire(ax, [(750, 760), (790, 760), (790, 696), (1600, 696)], RED, label="STO 1·2 (SR1)", lx=1000, ly=696)
    wire(ax, [(400, 520), (520, 520)], NAVY, label="Ethernet", lx=460, ly=545)
    wire(ax, [(1060, 520), (940, 520)], NAVY)
    wire(ax, [(940, 440), (1560, 440)], NAVY, label="EtherCAT · I/O", lx=1500, ly=465)
    wire(ax, [(730, 680), (730, 740)], RED, ls="--", label="SW 정지 요청 (SR1 직렬)", lx=600, ly=710)
    # 범례
    for k, (c, t) in enumerate([(ORG, "전력"), (RED, "안전 회로 (하드와이어)"), (NAVY, "신호 · 통신")]):
        ax.plot([60 + k * 330, 110 + k * 330], [300, 300], color=c, lw=3)
        ax.text(120 + k * 330, 300, t, fontsize=14, va="center", color=INK)
    ax.text(40, 250, "HW 인터록 6종 (인터페이스 규약 8장): SR1 정지군 = IL_ESTOP · IL_DOOR · IL_OVERLOAD 90 N → 히터 · 가스 · STO  /  "
            "SR2 가열 차단군 = IL_OVERTEMP 430 °C · IL_COOLANT 1 L/min · IL_H2_LEAK → 히터 (H$_2$는 가스도)",
            fontsize=13, color=INK)
    ax.text(40, 215, "기말 추가: 카메라 격납 센서 (SW 인터록, 동작 간섭 해석 결과) · 서보 브레이크 SBC · TC2 열전대식 한계 제어기 (과열 폭주 시뮬레이션 결과)",
            fontsize=14, color=RED)
    ax.text(40, 170, "참고 규격: ISO 13849-1 (PL d, Cat.3) · IEC 60204-1 · IEC 61800-5-2 (STO/SBC)", fontsize=13, color="#555")
    fig.savefig(path, facecolor="white"); plt.close(fig)


def wir02(path):
    fig, ax = canvas()
    ax.text(40, 1040, "하드와이어 안전 회로 · SR1 정지군 / SR2 가열 차단군 → K1·K2 이중 차단 · Q3 가스 · STO", fontsize=23,
            color=NAVY, fontweight="bold", va="center")

    def contact(x, y, nm=None, kind=None):
        ax.add_patch(Rectangle((x - 30, y - 18), 60, 36, fc="white", ec="white", zorder=3))
        ax.plot([x - 26, x - 8], [y, y], color=INK, lw=2.2, zorder=4)
        ax.plot([x + 8, x + 26], [y, y], color=INK, lw=2.2, zorder=4)
        ax.plot([x - 8, x - 8], [y - 14, y + 14], color=INK, lw=2.2, zorder=4)
        ax.plot([x + 8, x + 8], [y - 14, y + 14], color=INK, lw=2.2, zorder=4)
        ax.plot([x - 12, x + 12], [y - 16, y + 16], color=INK, lw=1.6, zorder=4)
        if nm:
            ax.text(x, y + 50, nm, ha="center", fontsize=12, color=INK)
            ax.text(x, y + 29, kind, ha="center", fontsize=10.5, color="#666")

    def chain(ya, yb, items, xr, label, col):
        ax.plot([80, 80], [yb - 30, ya + 30], color=INK, lw=3)
        ax.text(80, ya + 50, "+24 V", ha="center", fontsize=13)
        xs = np.linspace(190, 1110, len(items)) if len(items) > 3 else np.linspace(260, 900, len(items))
        for y, chn in ((ya, "A"), (yb, "B")):
            ax.plot([80, xr], [y, y], color=INK, lw=2.2)
            ax.text(xr - 10, y + 20, f"채널 {chn}", fontsize=11.5, ha="right", color="#555")
            for x, (nm, kind) in zip(xs, items):
                contact(x, y, nm if chn == "A" else None, kind)
        ax.text(40, ya + 92, label, fontsize=15.5, color=col, fontweight="bold")

    sr1 = [("IL_ESTOP", "ES1 NC"), ("IL_ESTOP", "ES2 NC"), ("IL_DOOR", "DOOR1 NC"), ("IL_DOOR", "DOOR2 NC"),
           ("IL_OVERLOAD", "> 90 N 비교기"), ("SW 정지", "제어기 릴레이")]
    sr2 = [("IL_OVERTEMP", "TC2 한계 + TS 430 °C"), ("IL_COOLANT", "FS ≥ 1 L/min"), ("IL_H2_LEAK", "H$_2$ 감지기")]
    chain(890, 820, sr1, 1290, "SR1 정지군 — 사람 · 기계 보호: 히터 · 가스 · Z 토크 모두 차단", RED)
    chain(660, 590, sr2, 1290, "SR2 가열 차단군 — 열 · 가스 보호: 히터만 차단, Z는 살려 SW가 후퇴 · 냉각", ORG)
    for (y0, y1, nm, sub) in ((780, 930, "SR1", "S11–S12 · S21–S22"), (550, 700, "SR2", "S11–S12 · S21–S22")):
        ax.add_patch(FancyBboxPatch((1290, y0), 230, y1 - y0, boxstyle="round,pad=0,rounding_size=12", fc="#FBE4E1", ec=RED, lw=2))
        ax.text(1405, y1 - 32, f"안전 릴레이 {nm}", ha="center", fontsize=15, color=RED, fontweight="bold")
        ax.text(1305, y1 - 70, sub, fontsize=11.5, color=INK)
        ax.text(1305, y1 - 98, "S33–S34 리셋 + 피드백", fontsize=11.5, color=INK)
        ax.text(1305, y1 - 126, "불일치 감시 · ≤ 20 ms", fontsize=11.5, color=INK)
    outs = [(910, "SR1 13–14 · SR2 13–14 직렬 → K1 코일"), (875, "SR1 23–24 · SR2 23–24 직렬 → K2 코일"),
            (840, "SR1 Q3 (반도체 출력) · H$_2$ 감지기 → 가스 밸브"), (805, "SR1 STO1 · STO2 → 서보 (SBC 브레이크)")]
    for y, nm in outs:
        ax.plot([1520, 1560], [y, y], color=RED, lw=2)
        ax.text(1565, y, nm, fontsize=11.5, va="center", color=INK)
    ax.plot([1520, 1545, 1545], [625, 625, 875], color=RED, lw=2, ls="--")
    ax.text(1560, 640, "SR2 출력은 K1 · K2 코일 경로에만 직렬", fontsize=11.5, color=ORG)
    ax.text(1560, 605, "(STO · Q3에는 들어가지 않음)", fontsize=11.5, color=ORG)
    ax.text(1160, 520, "리셋 버튼 (NO, 하강 에지) + K1 · K2 보조 b접점 직렬 → 용착 · 불일치 시 리셋 거부", fontsize=12, color=INK, ha="right")
    # 주회로
    ax.text(80, 485, "주회로", fontsize=15, color=ORG, fontweight="bold")
    ax.plot([80, 1500], [445, 445], color=ORG, lw=3)
    for x, nm in [(300, "누전차단기"), (560, "K1 주접점"), (820, "K2 주접점"), (1080, "48 V PSU → MOSFET"), (1380, "AlN 1 kW / 척 SSR")]:
        ax.add_patch(Rectangle((x - 95, 420), 190, 50, fc="white", ec=ORG, lw=2, zorder=3))
        ax.text(x, 445, nm, ha="center", va="center", fontsize=12, color="#8a4b12", zorder=4)
    ax.plot([80, 950], [365, 365], color=ORG, lw=2, ls=(0, (6, 4)))
    for x, nm in [(560, "Q3 안전 출력 24 V"), (820, "N$_2$/H$_2$ 밸브 NC")]:
        ax.add_patch(Rectangle((x - 95, 345), 190, 40, fc="white", ec=ORG, lw=1.6, zorder=3))
        ax.text(x, 365, nm, ha="center", va="center", fontsize=11.5, color="#8a4b12", zorder=4)
    ax.text(965, 365, "← 전원이 끊기면 밸브가 닫힌다 (fail-safe)", ha="left", va="center", fontsize=11.5, color="#8a4b12")
    ax.text(80, 300, "K1·K2 직렬: 한쪽 접점이 용착돼도 다른 쪽이 끊는다 (Cat.3 단일 고장 내성). 안전 릴레이 출력은 제어기를 거치지 않고, 제어기는 상태만 읽는다.",
            fontsize=13.5, color=INK)
    ax.text(80, 265, "신호 이름은 인터페이스 규약 8장 IL_ 이름과 같음 · SW 인터록 IL_QTIME · IL_CAM_HEAD · IL_TOOL_HOT 은 시퀀서 몫 (회로 없음)",
            fontsize=13.5, color=INK)
    T = S["tests"]
    ax.text(80, 215, f"고장 주입 시험 {sum(r['pass_'] for r in T)}/{len(T)} 통과 (test_hw_interlock.py)  ·  "
            "IL 6종 동작 · 55/90 N 2단 과하중 · SW 정지 요청 · 채널 불일치 · 자동 재기동 금지 · 접촉기 용착 · 응답 시간", fontsize=14, color=NAVY, fontweight="bold")
    fig.savefig(path, facecolor="white"); plt.close(fig)


if __name__ == "__main__":
    saf01(os.path.join(OUT, "SAF_01_과열폭주.png"))
    saf02(os.path.join(OUT, "SAF_02_비상정지타이밍.png"))
    wir01(os.path.join(WIR, "WIR_01_전장블록도.png"))
    wir02(os.path.join(WIR, "WIR_02_안전회로.png"))
    print("ok")
