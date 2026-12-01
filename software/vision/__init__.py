"""비전 정렬 모듈: 합성 영상, NCC 서브픽셀 검출, 아핀 캘리브레이션, 정렬 오차 계산."""
from .api import align
from .calib import apply_affine, fit_affine, nominal_affine, true_camera_affine
from .detect import detect_mark, flat_field
from .sim import AlignmentScene, SimCamera
from .synth import OpticsParams, make_template, render_mark

__all__ = ["align", "fit_affine", "apply_affine", "nominal_affine", "true_camera_affine",
           "detect_mark", "flat_field", "AlignmentScene", "SimCamera", "OpticsParams", "make_template", "render_mark"]
