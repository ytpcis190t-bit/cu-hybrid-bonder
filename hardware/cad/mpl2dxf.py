"""matplotlib 도면 → DXF 변환기.

도면 스크립트(sheets*.py 등)가 그린 그림을 PNG와 같은 배치 그대로 DXF로도 저장한다.
선 · 사각형 · 원 · 다각형 · 화살표 · 글자 · 표는 벡터(선 · 글자)로, 3D 음영 렌더(이미지)는 PNG 파일을 DXF IMAGE로 붙인다.
좌표는 '도면 용지' 기준 mm (그림 크기 인치 × 25.4) — PPT에 들어간 도면과 같은 모양 · 같은 글자.

사용: python mpl2dxf.py <출력폴더> <도면스크립트.py> [인자…]
      (스크립트의 savefig 가 불릴 때마다 같은 이름의 .dxf 를 출력폴더에 함께 만든다)
"""
import math
import os
import re
import runpy
import sys

import ezdxf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.collections import Collection  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.image import AxesImage  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.text import Text  # noqa: E402
from ezdxf.enums import TextEntityAlignment  # noqa: E402

SUB = str.maketrans("0123456789+-", "₀₁₂₃₄₅₆₇₈₉₊₋")
SUP = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")


def plain(s):
    """mathtext 를 일반 글자로: H$_2$ → H₂, 10$^{-3}$ → 10⁻³, $\\times$ → ×"""
    def conv(m):
        t = m.group(1)
        t = re.sub(r"_\{([^}]*)\}", lambda k: k.group(1).translate(SUB), t)
        t = re.sub(r"_(\w)", lambda k: k.group(1).translate(SUB), t)
        t = re.sub(r"\^\{([^}]*)\}", lambda k: k.group(1).translate(SUP), t)
        t = re.sub(r"\^(\w)", lambda k: k.group(1).translate(SUP), t)
        for a, b in ((r"\times", "×"), (r"\mu", "µ"), (r"\theta", "θ"), (r"\pm", "±"), (r"\sigma", "σ"),
                     (r"\Delta", "Δ"), (r"\approx", "≈"), (r"\leq", "≤"), (r"\geq", "≥"), (r"\circ", "°"),
                     (r"\rightarrow", "→"), (r"\cdot", "·"), (r"\mathrm", ""), (r"\,", " "), ("\\", "")):
            t = t.replace(a, b)
        return t.replace("{", "").replace("}", "")
    return re.sub(r"\$([^$]*)\$", conv, s)


def aci_rgb(c):
    r, g, b = [int(round(255 * v)) for v in matplotlib.colors.to_rgb(c)]
    return (r, g, b)


class Writer:
    def __init__(self, fig, path):
        self.fig, self.path = fig, path
        self.W, self.H = fig.get_size_inches() * 25.4
        self.px2mm = 25.4 / fig.dpi
        self.doc = ezdxf.new("R2010", setup=True)
        self.doc.units = ezdxf.units.MM
        self.doc.styles.new("KR", dxfattribs={"font": "malgun.ttf"})
        for nm, col in (("LINE", 7), ("FILL_EDGE", 7), ("TEXT", 7), ("IMAGE", 7)):
            self.doc.layers.add(nm, color=col)
        self.msp = self.doc.modelspace()
        self.n_img = 0

    def mm(self, disp):
        d = np.asarray(disp, float).reshape(-1, 2)
        return [(x * self.px2mm, y * self.px2mm) for x, y in d]

    def attrs(self, color, layer, lw_pt=None, dashed=False):
        a = {"layer": layer, "true_color": ezdxf.colors.rgb2int(aci_rgb(color))}
        if lw_pt:
            a["lineweight"] = int(min(211, max(13, round(lw_pt * 0.3528 * 100 / 5) * 5)))
        if dashed:
            a["linetype"] = "DASHED"
        return a

    def poly(self, pts, a, closed=False):
        pts = [p for p in pts if np.isfinite(p[0]) and np.isfinite(p[1])]
        if len(pts) >= 2:
            self.msp.add_lwpolyline(pts, close=closed, dxfattribs=a)

    def ppath(self, path, trans, a, closed_hint=False):
        for poly in path.to_polygons(trans, closed_only=False):
            if len(poly) < 2:
                continue
            closed = closed_hint and np.allclose(poly[0], poly[-1])
            self.poly(self.mm(poly), a, closed)

    # --- 아티스트별
    def line(self, ln):
        if not ln.get_visible() or len(ln.get_xydata()) < 1:
            return
        xy = ln.get_transform().transform(ln.get_xydata())
        ls = ln.get_linestyle()
        if ls not in ("None", "", " ") and len(xy) >= 2:
            self.poly(self.mm(xy), self.attrs(ln.get_color(), "LINE", ln.get_linewidth(), ls in ("--", ":", "-.", "dashed", "dotted")))
        m = ln.get_marker()
        if m not in (None, "None", "", " "):
            r = ln.get_markersize() * 0.3528 / 2
            for x, y in self.mm(xy):
                self.msp.add_circle((x, y), max(r, 0.3), dxfattribs=self.attrs(ln.get_markeredgecolor(), "LINE"))

    def patch(self, p):
        if not p.get_visible():
            return
        ec, fc = p.get_edgecolor(), p.get_facecolor()
        col = ec if ec[3] > 0 and p.get_linewidth() > 0 else fc
        if col[3] == 0:
            return
        a = self.attrs(col[:3], "FILL_EDGE", p.get_linewidth(), p.get_linestyle() in ("--", "dashed"))
        self.ppath(p.get_path(), p.get_transform(), a, True)

    def collection(self, c):
        if not c.get_visible():
            return
        paths = c.get_paths()
        if not len(paths):
            return
        from matplotlib.transforms import Affine2D, IdentityTransform
        ecs, fcs, lws = c.get_edgecolors(), c.get_facecolors(), c.get_linewidths()
        offs = c.get_offsets()
        tr, otr, trs = c.get_transform(), c.get_offset_transform(), c.get_transforms()
        marker = offs is not None and len(offs) > 0 and not np.allclose(offs, 0)
        n = max(len(paths), len(offs) if marker else 0)
        for i in range(n):
            pth = paths[i % len(paths)]
            ec = ecs[i % len(ecs)] if len(ecs) else None
            fc = fcs[i % len(fcs)] if len(fcs) else None
            col = ec if ec is not None and ec[3] > 0 and (len(lws) and lws[i % len(lws)] > 0) else fc
            if col is None or col[3] == 0:
                continue
            a = self.attrs(col[:3], "LINE", lws[i % len(lws)] if len(lws) else 0.5)
            if marker:
                t = Affine2D(trs[i % len(trs)]) if len(trs) else Affine2D()
                if isinstance(tr, IdentityTransform):
                    t = t + Affine2D().scale(self.fig.dpi / 72.0)
                else:
                    t = t + tr
                ox, oy = otr.transform(offs[i % len(offs)])
                t = t + Affine2D().translate(ox, oy) if isinstance(tr, IdentityTransform) else t
                for poly in pth.to_polygons(t, closed_only=False):
                    self.poly(self.mm(poly), a, True)
            else:
                self.ppath(pth, tr, a, True)

    def text(self, t):
        if not t.get_visible() or not t.get_text().strip():
            return
        s = plain(t.get_text())
        x, y = self.mm(t.get_transform().transform(t.get_position()))[0]
        h = t.get_fontsize() * 0.3528 * 0.72          # 글자 높이(대문자) ≈ 0.72 × 포인트 크기
        ha = {"left": "LEFT", "center": "CENTER", "right": "RIGHT"}[t.get_ha()]
        va = {"top": "TOP", "center": "MIDDLE", "center_baseline": "MIDDLE", "bottom": "BOTTOM", "baseline": "BOTTOM"}[t.get_va()]
        align = getattr(TextEntityAlignment, f"{va}_{ha}")
        lines = s.split("\n")
        dy = h * 1.6
        n = len(lines)
        if va == "TOP":
            starts = [y - k * dy for k in range(n)]
        elif va == "BOTTOM":
            starts = [y + (n - 1 - k) * dy for k in range(n)]
        else:
            starts = [y + ((n - 1) / 2 - k) * dy for k in range(n)]
        rot = t.get_rotation()
        col = t.get_color()
        for ln, yy in zip(lines, starts):
            e = self.msp.add_text(ln, height=h, rotation=rot, dxfattribs={**self.attrs(col, "TEXT"), "style": "KR"})
            e.set_placement((x, yy), align=align)

    def image(self, im, ax):
        if not im.get_visible():
            return
        arr = im.get_array()
        if arr is None:
            return
        rgba = im.to_rgba(arr, bytes=True) if arr.ndim == 2 else (np.asarray(arr) * (255 if np.asarray(arr).dtype != np.uint8 else 1)).astype(np.uint8)
        x0, x1, y0, y1 = im.get_extent()
        (dx0, dy0), (dx1, dy1) = im.get_transform().transform([(x0, y0), (x1, y1)])
        (mx0, my0), (mx1, my1) = self.mm([(dx0, dy0), (dx1, dy1)])
        self.n_img += 1
        base = os.path.splitext(os.path.basename(self.path))[0]
        png = f"{base}_img{self.n_img}.png"
        from PIL import Image
        img = Image.fromarray(rgba)
        if min(img.size) <= 2:                       # 1픽셀 폭 그라데이션 배경은 장식이라 넣지 않음
            self.n_img -= 1
            return
        if img.mode == "RGBA":                       # CAD 프로그램 대부분이 PNG 투명도를 무시 → 흰 바탕에 합성
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[3])
            img = bg
        if im.origin == "upper" and my0 > my1:
            pass
        if (y0 < y1) == (im.origin == "upper"):
            img = img.transpose(Image.FLIP_TOP_BOTTOM)
        img.save(os.path.join(os.path.dirname(self.path), png))
        idef = self.doc.add_image_def(filename=png, size_in_pixel=img.size)
        w, h = abs(mx1 - mx0), abs(my1 - my0)
        self.msp.add_image(idef, insert=(min(mx0, mx1), min(my0, my1)), size_in_units=(w, h), dxfattribs={"layer": "IMAGE"})

    def run(self):
        self.fig.canvas.draw()
        for p in self.fig.patches:
            self.patch(p)
        for t in self.fig.texts:
            self.text(t)
        for ax in self.fig.axes:
            if ax.patch.get_visible() and ax.axison:
                self.patch(ax.patch)
            for ch in ax.get_children():
                if isinstance(ch, AxesImage):
                    self.image(ch, ax)
                elif isinstance(ch, Line2D):
                    self.line(ch)
                elif isinstance(ch, Collection):
                    self.collection(ch)
                elif isinstance(ch, Patch) and ch is not ax.patch:
                    self.patch(ch)
                elif isinstance(ch, Text):
                    self.text(ch)
                elif hasattr(ch, "get_celld"):          # matplotlib table
                    for cell in ch.get_celld().values():
                        self.patch(cell)
                        self.text(cell.get_text())
            if ax.axison:
                for t in ax.get_xticklabels() + ax.get_yticklabels() + [ax.xaxis.label, ax.yaxis.label, ax.title]:
                    self.text(t)
                for sp in ax.spines.values():
                    self.patch(sp)
        # 용지 테두리
        self.msp.add_lwpolyline([(0, 0), (self.W, 0), (self.W, self.H), (0, self.H)], close=True, dxfattribs={"layer": "LINE", "color": 8})
        self.doc.saveas(self.path)


OUT = None
_orig = Figure.savefig


def savefig(self, fname, *a, **k):
    r = _orig(self, fname, *a, **k)
    if OUT and isinstance(fname, (str, os.PathLike)):
        p = os.path.join(OUT, os.path.splitext(os.path.basename(str(fname)))[0] + ".dxf")
        try:
            Writer(self, p).run()
            print("DXF", p)
        except Exception as e:  # noqa: BLE001
            import traceback; traceback.print_exc(); print("DXF 실패", p, e)
    return r


if __name__ == "__main__":
    OUT = os.path.abspath(sys.argv[1])
    os.makedirs(OUT, exist_ok=True)
    Figure.savefig = savefig
    script = os.path.abspath(sys.argv[2])
    sys.argv = [script] + sys.argv[3:]
    sys.path.insert(0, os.path.dirname(script))
    os.chdir(os.path.dirname(script))
    runpy.run_path(script, run_name="__main__")
