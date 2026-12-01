"""정렬 단계에서 시퀀서가 쓰는 비전 어댑터.

SimAligner: 비전 디지털 트윈(AlignmentScene)으로 실제 영상 처리를 돌린다.
    처음에 시편이 무작위로 몇 µm 어긋나 있고, 측정 → 스테이지 보정 → 재측정을 반복한다.
    보정에는 스테이지 반복성 오차(0.1 µm)가 섞인다.
    HMI 비전 탭이 쓸 수 있도록 마지막 영상·검출 위치·시도 이력·캘리브레이션 품질을 보관한다.
"""
import numpy as np

from software.vision import AlignmentScene, align, apply_affine, detect_mark, nominal_affine


class SimAligner:
    def __init__(self, seed=None, initial_offset_um=3.0, initial_theta_deg=0.02,
                 stage_repeat_um=0.1, stage_theta_deg=0.0005, tol_um=1.0):
        self.rng = np.random.default_rng(seed)
        self.scene = AlignmentScene(seed=seed)
        self.calib = self.scene.calibrate()
        self.stage_repeat_um = stage_repeat_um
        self.stage_theta_deg = stage_theta_deg
        self.tol_um = tol_um
        self.initial_offset_um = initial_offset_um
        self.initial_theta_deg = initial_theta_deg
        self.calib_quality = self._calibration_quality()
        self.reset()

    def reset(self):
        """새 시편: 무작위 초기 어긋남, 이력 비우기."""
        o, t = self.initial_offset_um, self.initial_theta_deg
        self.true = np.r_[self.rng.uniform(-o, o, 2), self.rng.uniform(-t, t)]
        self.history = []          # [{attempt, dx_um, dy_um, dtheta_deg, ok, true_dx_um, ...}]
        self.last_images = None    # {"top": [(img, origin), …], "bottom": […]}
        self.last_detections = None  # {"top": [(x, y, score), …], "bottom": […]} ROI 픽셀 좌표

    def _calibration_quality(self, n=20):
        """검증점 n 개로 캘리브레이션 전·후 오차를 잰다 (HMI 표시용)."""
        out = {}
        for key, cam in self.scene.cams.items():
            pts = self.rng.uniform(-500, 500, (n, 2))
            px = []
            for s in pts:
                img, origin = cam.shoot(s)
                x, y, _ = detect_mark(img, self.scene.template)
                px.append(np.array([x, y]) + origin)
            px = np.array(px)
            before = np.hypot(*(apply_affine(nominal_affine(cam.optics.um_per_px), px) - pts).T)
            after = np.hypot(*(apply_affine(self.calib[key], px) - pts).T)
            out[key] = {"before_max_um": float(before.max()),
                        "after_rms_um": float(np.sqrt(np.mean(after ** 2)))}
        return out

    def measure(self):
        tops, bottoms = self.scene.capture(*self.true)
        res = align(tops, bottoms, self.calib, self.scene.template, tol_um=self.tol_um)
        self.last_images = {"top": tops, "bottom": bottoms}
        self.last_detections = {k: [detect_mark(img, self.scene.template) for img, _ in v]
                                for k, v in self.last_images.items()}
        self.history.append({**{k: res[k] for k in ("dx_um", "dy_um", "dtheta_deg", "ok")},
                             "attempt": len(self.history) + 1,
                             "true_dx_um": float(self.true[0]), "true_dy_um": float(self.true[1]),
                             "true_dtheta_deg": float(self.true[2])})
        return res

    def correct(self, res):
        """측정값만큼 반대로 스테이지를 움직인다 (스테이지 오차 포함)."""
        move = -np.r_[res["dx_um"], res["dy_um"], res["dtheta_deg"]]
        err = np.r_[self.rng.normal(0, self.stage_repeat_um, 2),
                    self.rng.normal(0, self.stage_theta_deg)]
        self.true = self.true + move + err


class PerfectAligner:
    """비전 없이 항상 OK (빠른 시험용)."""

    history = []
    last_images = None
    last_detections = None
    calib_quality = None
    tol_um = 1.0

    def reset(self):
        pass

    def measure(self):
        return {"dx_um": 0.0, "dy_um": 0.0, "dtheta_deg": 0.0, "ok": True, "scores": []}

    def correct(self, res):
        pass
