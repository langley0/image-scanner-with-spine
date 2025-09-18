from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import cv2
import mediapipe as mp

from .config import ScanConfig


@dataclass
class DetectionResult:
    face_score: float
    face_area_ratio: float
    shoulder_span_ratio: float
    torso_height_ratio: float


class UpperBodyDetector:
    """Analyze images and ensure the face plus upper body are visible."""

    def __init__(self, config: ScanConfig) -> None:
        self.config = config
        self._mp_face = mp.solutions.face_detection.FaceDetection(
            model_selection=1,
            min_detection_confidence=config.face_confidence,
        )
        self._mp_pose = mp.solutions.pose.Pose(
            static_image_mode=True,
            model_complexity=1,
            enable_segmentation=False,
            min_detection_confidence=config.face_confidence,
        )

    def close(self) -> None:
        self._mp_face.close()
        self._mp_pose.close()

    def analyze(self, image_bgr) -> Optional[DetectionResult]:
        height, width = image_bgr.shape[:2]
        image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)

        face_result = self._mp_face.process(image_rgb)
        if not face_result.detections:
            return None

        detection = max(
            face_result.detections,
            key=lambda det: det.score[0] if det.score else 0.0,
        )
        face_score = detection.score[0] if detection.score else 0.0
        if face_score < self.config.face_confidence:
            return None

        bbox = detection.location_data.relative_bounding_box
        face_area_ratio = max(0.0, min(1.0, bbox.width * bbox.height))
        if face_area_ratio < self.config.min_face_area_ratio:
            return None

        pose_result = self._mp_pose.process(image_rgb)
        landmarks = pose_result.pose_landmarks
        if not landmarks:
            return None

        landmark_points: Dict[int, Tuple[float, float, float]] = {}
        for idx, lm in enumerate(landmarks.landmark):
            landmark_points[idx] = (lm.x, lm.y, lm.visibility)

        pose = mp.solutions.pose.PoseLandmark
        required_ids = [pose.NOSE, pose.LEFT_SHOULDER, pose.RIGHT_SHOULDER]
        for idx in required_ids:
            _, _, visibility = landmark_points.get(idx, (0.0, 0.0, 0.0))
            if visibility < self.config.pose_visibility:
                return None

        left_shoulder = landmark_points[pose.LEFT_SHOULDER]
        right_shoulder = landmark_points[pose.RIGHT_SHOULDER]
        shoulder_span_ratio = abs(left_shoulder[0] - right_shoulder[0])
        if shoulder_span_ratio < self.config.min_shoulder_span_ratio:
            return None

        torso_indices = [
            pose.NOSE,
            pose.LEFT_SHOULDER,
            pose.RIGHT_SHOULDER,
            pose.LEFT_ELBOW,
            pose.RIGHT_ELBOW,
            pose.LEFT_HIP,
            pose.RIGHT_HIP,
        ]
        visible: List[Tuple[float, float]] = []
        for idx in torso_indices:
            x, y, visibility = landmark_points.get(idx, (0.0, 0.0, 0.0))
            if visibility >= self.config.pose_visibility:
                visible.append((x, y))
        if len(visible) < 4:
            return None

        min_y = min(pt[1] for pt in visible)
        max_y = max(pt[1] for pt in visible)
        torso_height_ratio = max_y - min_y
        if torso_height_ratio < self.config.min_torso_height_ratio:
            return None

        return DetectionResult(
            face_score=face_score,
            face_area_ratio=face_area_ratio,
            shoulder_span_ratio=shoulder_span_ratio,
            torso_height_ratio=torso_height_ratio,
        )
