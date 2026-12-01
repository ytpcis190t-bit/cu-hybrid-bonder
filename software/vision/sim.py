"""카메라·스테이지 디지털 트윈: 캘리브레이션 촬영과 정렬 영상 생성.

HMI 비전 탭과 테스트에서 쓴다. 실제 장비에서는 이 부분이 카메라 드라이버로 바뀐다.
"""
import numpy as np

from .calib import fit_affine, true_camera_affine
from .detect import detect_mark
from .synth import OpticsParams, make_template, render_mark


class SimCamera:
    """한 시야(상부 또는 하부)의 카메라. 스테이지 좌표 [µm] 의 마크를 찍어 ROI 영상을 만든다."""

    def __init__(self, A_true=None, optics: OpticsParams = OpticsParams(), rng=None):
        self.optics = optics
        self.A_true = true_camera_affine(optics.um_per_px) if A_true is None else A_true
        self._A_inv = np.linalg.inv(np.vstack([self.A_true, [0, 0, 1]]))
        self.rng = rng if rng is not None else np.random.default_rng()

    def shoot(self, mark_um, theta_deg=0.0, illum_gradient=0.0):
        """마크가 스테이지 좌표 mark_um 에 있을 때의 ROI 영상과, ROI 원점 [px] 을 돌려준다."""
        px = (self._A_inv @ np.r_[mark_um, 1.0])[:2]
        origin = np.floor(px) - self.optics.roi_px // 2
        img = render_mark(px - origin, theta_deg, illum_gradient, p=self.optics, rng=self.rng)
        return img, origin

    def calibrate(self, template=None, span_um=500.0, n_grid=5, stage_repeat_um=0.1):
        """스테이지를 n×n 격자로 움직이며 찍어서 아핀 행렬을 추정한다 (중간고사 22쪽 절차)."""
        template = make_template(self.optics) if template is None else template
        g = np.linspace(-span_um, span_um, n_grid)
        stage = np.array([[a, b] for a in g for b in g])
        px = []
        for s in stage:
            img, origin = self.shoot(s)
            x, y, _ = detect_mark(img, template)
            px.append(np.array([x, y]) + origin)
        stage_meas = stage + self.rng.normal(0, stage_repeat_um, stage.shape)
        return fit_affine(np.array(px), stage_meas)


class AlignmentScene:
    """상부·하부 카메라 2대와 마크 2개(L, R)로 이루어진 정렬 장면."""

    def __init__(self, mark_sep_mm=6.5, seed=None, optics: OpticsParams = OpticsParams()):
        rng = np.random.default_rng(seed)
        self.sep_um = mark_sep_mm * 1000
        self.optics = optics
        self.template = make_template(optics)
        self.cams = {
            "top": SimCamera(true_camera_affine(optics.um_per_px, rot_deg=0.25), optics, rng),
            "bottom": SimCamera(true_camera_affine(optics.um_per_px, rot_deg=-0.15, scale_err=-0.001),
                                optics, rng),
        }

    def calibrate(self):
        return {k: cam.calibrate(self.template) for k, cam in self.cams.items()}

    def capture(self, dx_um=0.0, dy_um=0.0, dtheta_deg=0.0):
        """상부 시편이 하부 대비 (dx, dy, dθ) 만큼 어긋났을 때 L, R 마크를 찍는다.
        반환: (tops, bottoms), 각각 [(ROI 영상, ROI 원점), (…)] — align() 에 그대로 넣으면 된다.

        각 마크는 자기 시야 중심 근처에 있다고 보고, 시야별 좌표로 표현한다.
        """
        th = np.deg2rad(dtheta_deg)
        half = self.sep_um / 2
        tops, bottoms = [], []
        for sign in (-1, 1):                       # L: −, R: +
            # 회전 중심(두 마크 중점) 기준으로 상부 마크가 움직인 양
            rot = np.array([half * sign * (np.cos(th) - 1), half * sign * np.sin(th)])
            top_um = np.array([dx_um, dy_um]) + rot
            tops.append(self.cams["top"].shoot(top_um))
            bottoms.append(self.cams["bottom"].shoot(np.zeros(2)))
        return tops, bottoms
