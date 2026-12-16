"""Lightweight MediaPipe Pose Landmarker (Lite) fallback for seated desk presence."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

from faceclock.detectors.presence import resolve_model_path

DEFAULT_POSE_MODEL_PATH = resolve_model_path("pose_landmarker_lite.task")


@dataclass(frozen=True)
class PosePresenceResult:
    """Result of evaluating upper-body pose landmarks for seated desk presence."""

    person_seated: bool
    confidence: float
    reason: str


def evaluate_pose_landmarks(landmarks: list[object]) -> PosePresenceResult:
    """Check whether MediaPipe pose landmarks indicate a person seated at the desk."""
    if not landmarks or len(landmarks) < 13:
        return PosePresenceResult(False, 0.0, "No pose detected")

    left_sh = landmarks[11]
    right_sh = landmarks[12]
    l_vis = float(getattr(left_sh, "visibility", 0.0) or 0.0)
    r_vis = float(getattr(right_sh, "visibility", 0.0) or 0.0)
    sh_conf = (l_vis + r_vis) * 0.5
    if min(l_vis, r_vis) < 0.45 or sh_conf < 0.55:
        return PosePresenceResult(False, sh_conf, "Shoulders not visible")

    head_vis = max(
        float(getattr(landmarks[idx], "visibility", 0.0) or 0.0)
        for idx in (0, 7, 8)
    )
    if head_vis < 0.35:
        return PosePresenceResult(False, sh_conf, "Head not visible")

    mid_x = (float(left_sh.x) + float(right_sh.x)) * 0.5  # type: ignore[attr-defined]
    mid_y = (float(left_sh.y) + float(right_sh.y)) * 0.5  # type: ignore[attr-defined]
    if not (0.05 <= mid_x <= 0.95 and 0.12 <= mid_y <= 0.98):
        return PosePresenceResult(False, sh_conf, "Pose outside desk zone")

    return PosePresenceResult(True, sh_conf, f"Seated at desk (Pose {sh_conf:.0%})")


class PoseFallbackDetector:
    """CPU-friendly MediaPipe PoseLandmarker Lite fallback when face is angled away/down."""

    def __init__(self, model_path: Path = DEFAULT_POSE_MODEL_PATH) -> None:
        self.model_path = model_path
        self._landmarker = None
        if self.model_path.exists():
            try:
                base_options = mp.tasks.BaseOptions(model_asset_path=str(self.model_path))
                options = mp.tasks.vision.PoseLandmarkerOptions(
                    base_options=base_options,
                    running_mode=mp.tasks.vision.RunningMode.IMAGE,
                    num_poses=1,
                    min_pose_detection_confidence=0.55,
                    min_pose_presence_confidence=0.55,
                    min_tracking_confidence=0.55,
                )
                self._landmarker = mp.tasks.vision.PoseLandmarker.create_from_options(options)
            except Exception:
                self._landmarker = None

    @property
    def available(self) -> bool:
        return self._landmarker is not None

    def analyze_frame(self, frame_bgr: np.ndarray) -> PosePresenceResult:
        """Run PoseLandmarker Lite on a BGR frame and return seated desk status."""
        if self._landmarker is None or frame_bgr is None or frame_bgr.size == 0:
            return PosePresenceResult(False, 0.0, "Pose detector unavailable")

        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        res = self._landmarker.detect(mp_image)
        if not res.pose_landmarks:
            return PosePresenceResult(False, 0.0, "No pose detected")
        return evaluate_pose_landmarks(res.pose_landmarks[0])

    def close(self) -> None:
        if self._landmarker is not None:
            self._landmarker.close()
            self._landmarker = None
