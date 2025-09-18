from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ScanConfig:
    """Thresholds used while evaluating images."""

    min_width: int = 256
    min_height: int = 256
    min_face_area_ratio: float = 0.05
    min_shoulder_span_ratio: float = 0.18
    min_torso_height_ratio: float = 0.35
    face_confidence: float = 0.6
    pose_visibility: float = 0.5
