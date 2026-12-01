"""정렬 단계에서 시퀀서가 쓰는 비전 어댑터.

SimAligner: 비전 디지털 트윈(AlignmentScene)으로 실제 영상 처리를 돌린다.
    처음에 시편이 무작위로 몇 µm 어긋나 있고, 측정 → 스테이지 보정 → 재측정을 반복한다.
    보정에는 스테이지 반복성 오차(0.1 µm)가 섞인다.
"""
import numpy as np

from software.vision import AlignmentScene, align


class SimAligner:
    def __init__(self, seed=None, initial_offset_um=3.0, initial_theta_deg=0.02,
                 stage_repeat_um=0.1, stage_theta_deg=0.0005, tol_um=1.0):
        self.rng = np.random.default_rng(seed)
        self.scene = AlignmentScene(seed=seed)
        self.calib = self.scene.calibrate()
        self.stage_repeat_um = stage_repeat_um
        self.stage_theta_deg = stage_theta_deg
        self.tol_um = tol_um
        self.true = np.r_[self.rng.uniform(-initial_offset_um, initial_offset_um, 2),
                          self.rng.uniform(-initial_theta_deg, initial_theta_deg)]

    def measure(self):
        tops, bottoms = self.scene.capture(*self.true)
        return align(tops, bottoms, self.calib, self.scene.template, tol_um=self.tol_um)

    def correct(self, res):
        """측정값만큼 반대로 스테이지를 움직인다 (스테이지 오차 포함)."""
        move = -np.r_[res["dx_um"], res["dy_um"], res["dtheta_deg"]]
        err = np.r_[self.rng.normal(0, self.stage_repeat_um, 2),
                    self.rng.normal(0, self.stage_theta_deg)]
        self.true = self.true + move + err


class PerfectAligner:
    """비전 없이 항상 OK (빠른 시험용)."""

    def measure(self):
        return {"dx_um": 0.0, "dy_um": 0.0, "dtheta_deg": 0.0, "ok": True, "scores": []}

    def correct(self, res):
        pass
