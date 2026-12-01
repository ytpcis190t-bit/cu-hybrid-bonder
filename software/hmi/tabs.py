"""HMI 탭 — 작업 11번 비전 정렬, 12번 수율 예측."""
import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView,
                               QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from software.yield_sim.plot import COLORS as YIELD_COLORS

from . import theme as T

UM_PER_PX = 0.69
# 접합 면적률 색: 50 % 빨강 → 80 % (합격 기준) 노랑 → 100 % 진청록
AREA_CMAP = pg.ColorMap([0.0, 0.6, 0.8, 1.0], [T.RED, "#E8B931", "#5FB3A1", T.TEAL_DARK])


def _plot(title, xlabel, ylabel):
    w = pg.PlotWidget()
    p = w.getPlotItem()
    p.setTitle(title, color=T.INK, size="10pt")
    p.setLabel("bottom", xlabel)
    p.setLabel("left", ylabel)
    p.showGrid(x=True, y=True, alpha=0.2)
    return w


def _muted(text):
    lab = QLabel(text)
    lab.setWordWrap(True)
    lab.setStyleSheet(f"color:{T.MUTED};")
    return lab


# ── 11번: 비전 정렬 ─────────────────────────────────────────
class MarkView(pg.GraphicsLayoutWidget):
    """마크 ROI 영상 1장 + NCC 검출 위치 십자선."""

    def __init__(self, title):
        super().__init__()
        self.setMinimumSize(170, 190)
        self.vb = self.addViewBox(lockAspect=True, invertY=True)
        self.vb.setMouseEnabled(False, False)
        self.img = pg.ImageItem(axisOrder="row-major")
        self.vb.addItem(self.img)
        self.cross = pg.PlotDataItem(pen=pg.mkPen(T.ORANGE, width=1.8), connect="pairs")
        self.vb.addItem(self.cross)
        self.label = pg.LabelItem(title, color=T.INK, size="9pt")
        self.addItem(self.label, row=1, col=0)

    def display(self, img, det, title):
        self.img.setImage(img, levels=(0, 255))
        x, y, score = det
        ok = bool(np.isfinite(x))
        if ok:
            r = 60                                   # 십자선 반 길이 [px] (마크 50 µm ≈ 72 px)
            self.cross.setData([x - r, x + r, x, x], [y, y, y - r, y + r])
        else:
            self.cross.setData([], [])
        self.vb.setRange(xRange=(0, img.shape[1]), yRange=(0, img.shape[0]), padding=0)
        self.label.setText(f"{title} · NCC {score:.3f}")


class VisionTab(QWidget):
    def __init__(self):
        super().__init__()
        g = QGridLayout(self)
        g.setContentsMargins(8, 8, 8, 8)

        box = QGroupBox("2시야 카메라 영상 (최근 측정) — 주황 십자선: NCC 서브픽셀 검출 위치")
        bl = QGridLayout(box)
        self.views = {}
        for r, cam in enumerate(("top", "bottom")):
            for c, side in enumerate(("L", "R")):
                v = MarkView(f"{'상부(다이)' if cam == 'top' else '하부(기판)'} {side}")
                bl.addWidget(v, r, c)
                self.views[(cam, c)] = v
        g.addWidget(box, 0, 0, 2, 1)

        self.scatter = _plot("정렬 오차 (측정값)", "Δx [µm]", "Δy [µm]")
        p = self.scatter.getPlotItem()
        p.setAspectLocked(True)
        p.setXRange(-4, 4)
        p.setYRange(-4, 4)
        tol = pg.QtWidgets.QGraphicsRectItem(-1, -1, 2, 2)
        tol.setPen(pg.mkPen(T.GREEN, width=1.5, style=Qt.DashLine))
        tol.setBrush(pg.mkBrush(30, 142, 78, 25))
        p.addItem(tol)
        self.path = p.plot(pen=pg.mkPen(T.MUTED, width=1, style=Qt.DotLine))
        self.points = pg.ScatterPlotItem(size=11)
        p.addItem(self.points)
        g.addWidget(self.scatter, 0, 1)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["회차", "Δx [µm]", "Δy [µm]", "Δθ [°]", "판정"])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setMaximumHeight(130)
        rv.addWidget(self.table)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.RichText)
        rv.addWidget(self.info)
        rv.addWidget(_muted(
            "흐름: 마크 촬영 → NCC 템플릿 매칭 + 2D 포물선 보간 → 시야별 아핀 행렬로 µm 변환 → "
            "상·하 차이로 Δx, Δy, Δθ 계산 → ±1 µm 밖이면 스테이지 보정 후 재측정 (최대 3회)."))
        rv.addStretch(1)
        g.addWidget(right, 1, 1)
        g.setColumnStretch(0, 3)
        g.setColumnStretch(1, 2)
        self._n = -1

    def update_from(self, aligner):
        hist = getattr(aligner, "history", None) or []
        if len(hist) == self._n:
            return
        self._n = len(hist)
        imgs = getattr(aligner, "last_images", None)
        dets = getattr(aligner, "last_detections", None)
        if imgs and dets:
            for cam in ("top", "bottom"):
                for i in range(2):
                    side = "L" if i == 0 else "R"
                    name = f"{'상부' if cam == 'top' else '하부'} {side}"
                    self.views[(cam, i)].display(imgs[cam][i][0], dets[cam][i], name)
        xs = [h["dx_um"] for h in hist]
        ys = [h["dy_um"] for h in hist]
        self.path.setData(xs, ys)
        self.points.setData([{"pos": (x, y), "brush": pg.mkBrush(T.GREEN if h["ok"] else T.ORANGE),
                              "pen": pg.mkPen("w"), "symbol": "o"} for x, y, h in zip(xs, ys, hist)])
        self.table.setRowCount(len(hist))
        for r, h in enumerate(hist):
            vals = [str(h["attempt"]), f"{h['dx_um']:+.3f}", f"{h['dy_um']:+.3f}",
                    f"{h['dtheta_deg']:+.5f}", "OK" if h["ok"] else "NG → 보정"]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 4:
                    it.setForeground(pg.mkColor(T.GREEN if h["ok"] else T.ORANGE))
                self.table.setItem(r, c, it)
        q = getattr(aligner, "calib_quality", None)
        lines = []
        if hist:
            h = hist[-1]
            err = np.hypot(h["dx_um"] - h["true_dx_um"], h["dy_um"] - h["true_dy_um"])
            lines.append(f"<b>최근 측정</b>: Δx {h['dx_um']:+.3f} µm, Δy {h['dy_um']:+.3f} µm, "
                         f"Δθ {h['dtheta_deg']:+.5f}° → <b>{'OK' if h['ok'] else 'NG'}</b><br>"
                         f"측정 오차 (디지털 트윈 참값 대비): {err * 1000:.0f} nm")
        if q:
            lines.append("<b>아핀 캘리브레이션</b> (5×5 격자, 검증점 20개)<br>" + "<br>".join(
                f"{'상부' if k == 'top' else '하부'}: 보정 전 최대 {v['before_max_um']:.2f} µm → "
                f"보정 후 RMS {v['after_rms_um'] * 1000:.0f} nm" for k, v in q.items()))
        if not lines:
            lines.append(f"<span style='color:{T.MUTED}'>공정이 정렬 단계에 오면 영상과 결과가 표시됩니다.</span>")
        self.info.setText("<br><br>".join(lines))


# ── 12번: 수율 예측 ─────────────────────────────────────────
class YieldTab(QWidget):
    def __init__(self):
        super().__init__()
        g = QGridLayout(self)
        g.setContentsMargins(8, 8, 8, 8)

        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        self.headline = QLabel()
        self.headline.setStyleSheet(f"font-size:20px; font-weight:800; color:{T.TEAL_DARK};")
        top.addWidget(self.headline, 1)
        top.addWidget(QLabel("표시"))
        self.mode = QComboBox()
        self.mode.addItems(["판정 (합격 / 불량 원인)", "접합 면적률"])
        self.mode.currentIndexChanged.connect(lambda _: self._draw_map())
        top.addWidget(self.mode)
        lv.addLayout(top)
        self.map = pg.PlotWidget()
        mp = self.map.getPlotItem()
        mp.setAspectLocked(True)
        mp.hideAxis("left")
        mp.hideAxis("bottom")
        mp.setMouseEnabled(False, False)
        circle = pg.QtWidgets.QGraphicsEllipseItem(-75, -75, 150, 150)
        circle.setPen(pg.mkPen("#5D7185", width=1.2))
        circle.setBrush(pg.mkBrush("#F3F6F9"))
        mp.addItem(circle)
        self.dies = pg.ScatterPlotItem(pxMode=False, symbol="s", size=9.2)
        mp.addItem(self.dies)
        mp.setRange(xRange=(-80, 80), yRange=(-80, 80))
        lv.addWidget(self.map, 1)
        self.legend = QLabel()
        self.legend.setTextFormat(Qt.RichText)
        lv.addWidget(self.legend)
        g.addWidget(left, 0, 0, 2, 1)

        self.c_rq = _plot("표면 거칠기 Rq 에 따른 수율 (나머지는 현재 레시피)", "Rq [nm]", "수율 [%]")
        self.c_time = _plot("본딩 시간에 따른 수율", "본딩 시간 [min]", "수율 [%]")
        for w in (self.c_rq, self.c_time):
            w.getPlotItem().setYRange(0, 100)
        self.l_rq = self.c_rq.plot(pen=pg.mkPen(T.TEAL, width=2), symbol="o", symbolSize=6,
                                   symbolBrush=T.TEAL)
        self.m_rq = pg.ScatterPlotItem(size=14, brush=pg.mkBrush(T.ORANGE), pen=pg.mkPen("w"))
        self.c_rq.addItem(self.m_rq)
        self.l_time = self.c_time.plot(pen=pg.mkPen(T.TEAL, width=2), symbol="o", symbolSize=6,
                                       symbolBrush=T.TEAL)
        self.m_time = pg.ScatterPlotItem(size=14, brush=pg.mkBrush(T.ORANGE), pen=pg.mkPen("w"))
        self.c_time.addItem(self.m_time)
        g.addWidget(self.c_rq, 0, 1)
        g.addWidget(self.c_time, 1, 1)
        self.detail = QLabel()
        self.detail.setWordWrap(True)
        self.detail.setTextFormat(Qt.RichText)
        g.addWidget(self.detail, 2, 0, 1, 2)
        g.setColumnStretch(0, 1)
        g.setColumnStretch(1, 1)
        self._res = None
        self.update_from(None)

    def update_from(self, res):
        if res is self._res and res is not None:
            return
        self._res = res
        if not res:
            self.headline.setText("예측 수율 —")
            self.dies.setData([])
            self.l_rq.setData([], [])
            self.l_time.setData([], [])
            self.m_rq.setData([])
            self.m_time.setData([])
            self.legend.setText("")
            self.detail.setText(f"<span style='color:{T.MUTED}'>공정이 끝나면 레시피 기준 웨이퍼 수율을 "
                                "Monte Carlo 로 예측해 표시합니다 (Liu 2015 모델, 150 mm 웨이퍼 137 다이).</span>")
            return
        lo, hi = res["yield_ci95"]
        self.headline.setText(f"예측 수율 {res['yield'] * 100:.1f} %  "
                              f"<span style='font-size:13px; color:{T.MUTED}'>(95 % 구간 {lo * 100:.1f}–{hi * 100:.1f} %)</span>")
        self.headline.setTextFormat(Qt.RichText)
        self._draw_map()
        inp = res["inputs"]
        if "sweep_rq" in res:
            x, y = res["sweep_rq"]
            self.l_rq.setData(x, np.array(y) * 100)
            self.m_rq.setData([inp["rq_nm"]], [res["yield"] * 100])
            x, y = res["sweep_time"]
            self.l_time.setData(x, np.array(y) * 100)
            self.m_time.setData([inp["bond_time_min"]], [res["yield"] * 100])
        pm = res["pass_map"]
        n = len(pm)
        cnt = {k: int((pm == k).sum()) for k in ("pass", "fail_area", "fail_particle")}
        self.detail.setText(
            f"<b>입력</b>: 계면 온도 {res['interface_temp_c']:.0f} °C"
            f" (본딩 {inp['bond_temp_c']:.0f} °C, 툴–척 ΔT {inp['delta_t_tool_chuck_k']:.0f} K) · "
            f"본딩 {inp['bond_time_min']:.0f} min · Rq {inp['rq_nm']:.1f} nm · (111) {inp['f111']:.2f}<br>"
            f"<b>대표 웨이퍼</b>: 합격 {cnt['pass']}/{n} · 면적 부족 {cnt['fail_area']} · 입자 결함 {cnt['fail_particle']} · "
            f"공칭 접합 면적률 {res['area_ratio_mean'] * 100:.1f} % (합격 기준 80 %)<br>"
            f"<span style='color:{T.MUTED}'>주황 점 = 현재 레시피. 가장자리는 온도가 약 5 °C 낮아 면적 부족 불량이 먼저 생깁니다.</span>")

    def _draw_map(self):
        res = self._res
        if not res:
            return
        xy = res["die_xy_mm"]
        if self.mode.currentIndex() == 0:
            brushes = [pg.mkBrush(YIELD_COLORS[s]) for s in res["pass_map"]]
            self.legend.setText(" ".join(
                f"<span style='color:{YIELD_COLORS[k]}'>■</span> {t}&nbsp;&nbsp;" for k, t in
                [("pass", "합격"), ("fail_area", "불량: 접합 면적 부족"), ("fail_particle", "불량: 입자 결함")]))
        else:
            a = np.clip((res["area_ratio_map"] - 0.5) / 0.5, 0, 1)    # 50 % → 0, 100 % → 1
            cols = AREA_CMAP.map(a, mode="qcolor")
            brushes = [pg.mkBrush(c) for c in cols]
            self.legend.setText(
                f"접합 면적률: <span style='color:{T.RED}'>■</span> 50 % 이하 → "
                f"<span style='color:#E8B931'>■</span> 80 % (합격 기준) → "
                f"<span style='color:{T.TEAL_DARK}'>■</span> 100 %")
        self.dies.setData(pos=xy, brush=brushes, pen=pg.mkPen("w", width=0.5))
