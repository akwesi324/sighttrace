"""Defensive detection: spot manipulated images, and gauge a face dataset's re-identification risk."""
from .deepfake import analyze_image  # noqa: F401
from .reid_risk import assess_dataset  # noqa: F401
