"""시연 영상 자동 녹화 (작업 18번 백업 영상) — 실제 HMI 를 화면 없이 조작하며 프레임을 찍어 mp4 로 만든다.

실행:  python tools/record_demo.py [출력.mp4]       (ffmpeg 필요, 약 10분)

- docs/demo_script.md 의 8장면을 그대로 조작한다 (버튼 클릭은 주황 테두리로 표시).
- 화면 아래 자막 띠에 장면 제목과 설명을 넣는다. 음성은 없음 (편집에서 녹음해 덧입히기).
- 시뮬레이션은 HMI 와 같은 SimController.advance() 로 진행 → 실제 HMI 와 같은 동작.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from PySide6.QtCore import QPoint, QRect  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from software.control.sequencer import Step  # noqa: E402
from software.hmi.controller import SimController  # noqa: E402
from software.hmi.main import _pick_font, build_runtime  # noqa: E402
from software.hmi.main_window import MainWindow  # noqa: E402

W, H, CAP, FPS = 1600, 960, 120, 10
FONT_DIR = "/usr/share/fonts/opentype/noto/"
F_TITLE = ImageFont.truetype(FONT_DIR + "NotoSansCJK-Bold.ttc", 26, index=1)
F_TEXT = ImageFont.truetype(FONT_DIR + "NotoSansCJK-Regular.ttc", 25, index=1)
F_TAG = ImageFont.truetype(FONT_DIR + "NotoSansCJK-Bold.ttc", 18, index=1)
ORANGE = (224, 122, 63)
TEAL = (22, 166, 194)
# Noto CJK KR 에 없는 아래·위 첨자 글자 → 보통 글자 (자막에 □ 로 나오던 문제)
_GLYPH = str.maketrans({"₂": "2", "⁻": "-", "⁰": "0", "¹": "1", "²": "2", "³": "3"})


class Recorder:
    def __init__(self, out):
        self.app = QApplication.instance() or QApplication(sys.argv)
        _pick_font(self.app)
        self.ff = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
             "-s", f"{W}x{H + CAP}", "-r", str(FPS), "-i", "-",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
        self.win = None
        self.title, self.text = "", ""
        self.hl = None            # (QRect, 라벨, 남은 프레임)
        self.n = 0

    # ── 세션 (HMI 실행 1회) ────────────────────────────────
    def session(self, delay_ms=5.0):
        if self.win:
            self.win.timer.stop()
            self.win.close()
            self.win.deleteLater()
            self.app.processEvents()
        rt, name = build_runtime(0, tempfile.mkdtemp(), delay_ms)
        self.ctl = SimController(rt)
        self.win = MainWindow(self.ctl, name)
        self.win.timer.stop()                    # 갱신은 프레임마다 직접
        self.win.resize(W, H)
        self.win.show()
        self.app.processEvents()

    @property
    def seq(self):
        return self.ctl.rt.seq

    # ── 프레임 ────────────────────────────────────────────
    def frame(self, sim=True):
        if sim:
            self.ctl.advance(1.0 / FPS)
        self.win.refresh()
        self.app.processEvents()
        img = self.win.grab().toImage().convertToFormat(QImage.Format_RGB888)
        w, h, bpl = img.width(), img.height(), img.bytesPerLine()
        arr = np.frombuffer(img.constBits(), np.uint8, count=img.sizeInBytes()).reshape(h, bpl)[:, :w * 3]
        shot = Image.fromarray(arr.reshape(h, w, 3).copy()).resize((W, H))
        canvas = Image.new("RGB", (W, H + CAP), (24, 30, 38))
        canvas.paste(shot, (0, 0))
        d = ImageDraw.Draw(canvas)
        if self.hl:
            r, label, left = self.hl
            x0, y0, x1, y1 = r.left() - 4, r.top() - 4, r.right() + 4, r.bottom() + 4
            d.rounded_rectangle((x0, y0, x1, y1), radius=8, outline=ORANGE, width=4)
            if label:
                tw = d.textlength(label, font=F_TAG)
                ty = y0 - 30 if y0 > 34 else y1 + 6
                d.rounded_rectangle((x0, ty, x0 + tw + 16, ty + 26), radius=6, fill=ORANGE)
                d.text((x0 + 8, ty + 1), label, font=F_TAG, fill="white")
            self.hl = (r, label, left - 1) if left > 1 else None
        d.rectangle((0, H, 8, H + CAP), fill=TEAL)
        d.text((26, H + 12), self.title.translate(_GLYPH), font=F_TITLE, fill=(120, 214, 232))
        for i, line in enumerate(self.text.translate(_GLYPH).split("\n")[:2]):
            d.text((26, H + 50 + i * 33), line, font=F_TEXT, fill="white")
        self.ff.stdin.write(canvas.tobytes())
        self.n += 1

    def hold(self, sec, sim=True):
        for _ in range(max(1, int(sec * FPS))):
            self.frame(sim)

    def until(self, pred, max_sec, min_sec=0.0, on_frame=None):
        k = 0
        while k < max_sec * FPS and (k < min_sec * FPS or not pred()):
            if on_frame:
                on_frame()
            self.frame()
            k += 1

    def say(self, title=None, text=""):
        if title is not None:
            self.title = title
        self.text = text

    # ── 강조 · 클릭 ───────────────────────────────────────
    def rect_of(self, w):
        p = w.mapTo(self.win, QPoint(0, 0))
        return QRect(p.x(), p.y(), w.width(), w.height())

    def point(self, w, label="", sec=2.0, rect=None):
        self.hl = (rect or self.rect_of(w), label, int(sec * FPS))
        self.hold(sec)

    def click(self, w, label="클릭", action=None):
        self.hl = (self.rect_of(w), label, int(1.4 * FPS))
        self.hold(0.8)
        (action or w.click)()
        self.hold(0.6)

    def button(self, text_start):
        for b in self.win.findChildren(QPushButton):
            if b.text().replace(" ", "").startswith(text_start.replace(" ", "")):
                return b
        raise KeyError(text_start)

    def speed(self, idx):
        self.click(self.win.speed, ["배속 1×", "배속 10×", "배속 60×"][idx],
                   action=lambda: self.win.speed.setCurrentIndex(idx))

    def tab(self, idx, label):
        bar = self.win.tabs.tabBar()
        r = bar.tabRect(idx)
        p = bar.mapTo(self.win, r.topLeft())
        self.hl = (QRect(p.x(), p.y(), r.width(), r.height()), label, int(1.4 * FPS))
        self.hold(0.8)
        self.win.tabs.setCurrentIndex(idx)
        self.hold(0.6)

    def recover(self):
        self.say(text="원인이 남은 채로는 RESET 이 거부됩니다 → 알람 확인 → 고장 원인 제거 → RESET")
        self.click(self.win.btn_ack, "알람 확인")
        self.hold(1.0)
        self.click(self.button("고장 원인 제거"), "고장 원인 제거")
        self.hold(1.0)
        self.click(self.win.btn_reset, "RESET")
        self.until(lambda: self.seq.step == Step.IDLE, 4, min_sec=1.5)
        self.say(text="안전 릴레이가 다시 붙고 '대기'로 복귀")
        self.hold(2.5)

    def run_to_bond(self):
        self.speed(2)
        self.click(self.win.btn_start, "START")
        self.until(lambda: self.seq.step == Step.BOND and self.seq.hold_t is not None, 60)
        self.speed(0)
        self.hold(1.5)

    def close(self):
        self.ff.stdin.close()
        self.ff.wait()


STEP_TEXT = {
    "LOADLOCK_PURGE": "① 로드락 N₂ 퍼지 — 산소 · 수분 제거",
    "REDUCTION": "② 150 °C N₂/H₂ 4 % 환원 — Cu 표면 산화막 제거",
    "ALIGN": "③ 비전 정렬 — 상·하부 L/R 마크 NCC 검출, 허용 ±1 µm",
    "TACK": "④ 상압 가접합 5 N — 진공에서는 웨이퍼를 잡을 수 없어서 배기 전에 고정",
    "PUMPDOWN": "⑤ 10^-3 Torr (0.001 Torr) 배기 — 압력 타일 확인",
    "BOND": "⑥ 본딩 250 °C · 44 N — 정상상태 구간은 빨리감기로 건너뜀",
    "COOL": "⑦ 냉각 100 °C 까지 — 하중 해제",
    "UNLOAD": "⑧ 언로드",
}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    out = Path(argv[0]) if argv else ROOT / "simulation" / "videos" / "demo_v1.0_auto.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    r = Recorder(out)
    r.session(5.0)
    win = r.win

    # 1 인트로
    r.say("1 · 인트로  Cu–Cu 하이브리드 TC 본더 디지털 트윈 HMI",
          "실제 장비 대신 SIL 펌웨어(1 ms) → 통신 지연 5 ms → HW 안전 회로 모델 → 장비 물리 모델이 연결되어 있습니다")
    r.hold(2.0)
    r.point(win.progress.parentWidget(), "공정 단계", 2.5)
    r.point(win.recipe, "레시피", 2.0)
    r.point(win.tabs, "실시간 그래프", 2.0)
    r.point(win.il, "인터록 (HW SR1 · SR2 / SW)", 2.5)

    # 2 정상 공정
    r.say("2 · 정상 공정 1 사이클  (표준 레시피 250 °C · 44 N · 30 min, 배속 60×)",
          "시퀀서가 퍼지부터 언로드까지 자동 진행 — 정상상태는 빨리감기로 건너뛰어 30분 공정을 약 35초에")
    r.speed(2)
    r.click(win.btn_start, "START")

    def step_caption():
        t = STEP_TEXT.get(r.seq.step.value)
        if t:
            r.text = t + ("\n본딩 온도 오버슈트 약 1 °C (중간 설계 구조는 트윈에서 21 °C)" if r.seq.step == Step.BOND else "")
    r.until(lambda: r.seq.step == Step.DONE, 120, on_frame=step_caption)
    r.say(text="완료 — Liu 모델 몬테카를로로 예측 수율 93.4 % (137 다이)")
    r.point(win.msg, "예측 수율", 4.0)

    # 3 비전 · 수율
    r.say("3 · 비전 정렬 · 수율 예측 탭",
          "NCC + 서브픽셀 보간 + 아핀 보정으로 정렬 오차 계산 → 허용 ±1 µm 안이면 진행, 벗어나면 재시도 · 중단")
    r.tab(1, "비전 정렬")
    r.hold(5.0)
    r.say(text="137 다이 접합 면적률 웨이퍼 맵 + 레시피 민감도 곡선\n오른쪽 곡선: 표면 거칠기 Rq 2.5 → 4.0 nm 이면 예측 수율 93 % → 약 13 % (공정 전에 레시피 민감도 확인)")
    r.tab(2, "수율 예측")
    r.hold(7.0)
    r.tab(0, "공정 모니터")

    # 4 SR1 도어
    r.say("4 · HW 안전 회로 SR1 정지군 — 도어 열림", "본딩 중 도어를 엽니다 (배속을 1× 로 낮춤)")
    r.run_to_bond()
    r.click(r.button("도어 열림"), "도어 열림 · SR1")
    r.say(text="도어 스위치 → SR1 이 SW 를 거치지 않고 히터 전원 · 모터 STO · 가스 밸브 전원 차단\n알람 A002, 공정 FAULT")
    r.hold(3.0)
    r.point(win.il, "SR1 정지군 이상", 2.5)
    r.say(text="원인이 남은 상태에서 RESET → 거부")
    r.click(win.btn_reset, "RESET")
    r.point(win.result_label, "리셋 불가", 2.5)
    r.recover()

    # 5 히터 단락
    r.say("5 · SW 감시 → SR1 — 히터 MOSFET 단락", "히터 출력 명령이 0 인데도 온도가 계속 오르는 고장")
    r.run_to_bond()
    r.click(r.button("히터 MOSFET 단락"), "히터 MOSFET 단락")
    r.say(text="명령 0 인데 0.5 s 에 +30 K → 펌웨어가 단락으로 판단, 알람 A010 → SW 정지 요청으로 SR1 이 히터 전원 차단\n"
               "SIL: 서모스탯만 718 °C → TC2 한계 + 펌웨어 감시 320 °C")
    r.hold(6.0)
    r.recover()

    # 6 SR2 냉각수
    r.say("6 · HW 안전 회로 SR2 가열 차단군 — 냉각수 부족", "냉각수 · H₂ 누설 · 과열은 SR2: 모터는 두고 히터만 차단")
    r.run_to_bond()
    r.click(r.button("냉각수 부족"), "냉각수 부족 · SR2")
    r.say(text="알람 A004 — SR1 정상 · SR2 이상 (위험 종류에 따라 끊는 범위를 나눔)")
    r.hold(2.0)
    r.point(win.il, "SR1 정상 · SR2 이상", 3.5)
    r.recover()

    # 7 통신 지연
    r.session(9.0)
    win = r.win
    r.say("7 · 통신 지연 운용 규칙 — 9 ms", "통신 지연 9 ms: 8 ms 초과 경고 A901 — 공정은 계속")
    r.hold(1.0)
    r.speed(2)
    r.click(win.btn_start, "START")
    r.until(lambda: any(a["code"] == "A901" for a in r.seq.alarms.visible()), 20, min_sec=3)
    r.point(win.alarm_table, "A901 경고", 4.0)
    r.session(12.0)
    win = r.win
    r.say("7 · 통신 지연 운용 규칙 — 12 ms",
          "통신 지연 12 ms: 시작하자마자 A902 로 가압 거부 → 하중 루프가 발산하기 전에 정지\n(중간고사: 13 ms 에서 불안정하다는 계산만 있었음)")
    r.hold(1.0)
    r.click(win.btn_start, "START")
    r.hold(1.5)
    r.point(win.alarm_table, "A901 · A902", 4.5)

    # 8 마무리
    r.say("8 · 검증", "자동 테스트 132개 · SIL 교차 확인 9/9 · 시퀀서 연결 교차 확인 11/11 — 코드 v1.0-rc3\n"
                     "github.com/ytpcis190t-bit/cu-hybrid-bonder")
    r.hold(5.0)
    r.close()
    print(f"저장: {out}  ({r.n / FPS:.0f} s, {r.n} 프레임)")


if __name__ == "__main__":
    main()
