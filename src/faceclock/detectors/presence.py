"""Local webcam presence and head-pose attention detector using MediaPipe Face Landmarker."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

# Generic 3D face model points (nose tip, chin, eye corners, mouth corners)
_FACE_3D_MODEL = np.array(
    [
        (0.0, 0.0, 0.0),          # Nose tip (1)
        (0.0, -330.0, -65.0),     # Chin (152)
        (-225.0, 170.0, -135.0),  # Left eye left corner (33)
        (225.0, 170.0, -135.0),   # Right eye right corner (263)
        (-150.0, -150.0, -125.0), # Left mouth corner (61)
        (150.0, -150.0, -125.0),  # Right mouth corner (291)
    ],
    dtype=np.float64,
)
_LANDMARK_INDICES = (1, 152, 33, 263, 61, 291)

def resolve_default_model_path() -> Path:
    """Locate face_landmarker.task both in dev mode and inside a PyInstaller bundle."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "models" / "face_landmarker.task"
        if bundled.exists():
            return bundled
    repo_relative = Path(__file__).resolve().parents[3] / "models" / "face_landmarker.task"
    if repo_relative.exists():
        return repo_relative
    return Path("models") / "face_landmarker.task"


DEFAULT_MODEL_PATH = resolve_default_model_path()


@dataclass
class PresenceResult:
    """Result of evaluating a single camera frame."""

    face_detected: bool
    is_studying: bool
    reason: str
    yaw: float | None = None
    pitch: float | None = None
    annotated_frame: np.ndarray | None = None


def evaluate_head_pose(
    pitch: float,
    yaw: float,
    max_yaw_degrees: float = 35.0,
    max_pitch_up_degrees: float = 25.0,
    min_pitch_down_degrees: float = -35.0,
) -> tuple[bool, str]:
    """Determine whether head orientation indicates desk/study attention."""
    if abs(yaw) > max_yaw_degrees:
        return False, f"Looking away (yaw {yaw:.0f}°)"
    if pitch > max_pitch_up_degrees:
        return False, f"Looking up (pitch {pitch:.0f}°)"
    if pitch < min_pitch_down_degrees:
        return False, f"Looking too far down (pitch {pitch:.0f}°)"
    return True, "Studying (attentive)"


class FacePresenceDetector:
    """Evaluates webcam frames locally using MediaPipe Face Landmarker or Haar fallback."""

    def __init__(
        self,
        model_path: Path = DEFAULT_MODEL_PATH,
        detection_mode: str = "landmarker",
        max_yaw_degrees: float = 35.0,
        max_pitch_up_degrees: float = 25.0,
        min_pitch_down_degrees: float = -35.0,
    ) -> None:
        self.model_path = model_path
        self.detection_mode = detection_mode
        self.max_yaw_degrees = max_yaw_degrees
        self.max_pitch_up_degrees = max_pitch_up_degrees
        self.min_pitch_down_degrees = min_pitch_down_degrees

        self._landmarker: mp.tasks.vision.FaceLandmarker | None = None
        self._haar = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        self._init_landmarker()

    def _init_landmarker(self) -> None:
        if self.detection_mode != "landmarker" or not self.model_path.exists():
            self._landmarker = None
            return

        options = mp.tasks.vision.FaceLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(self.model_path)),
            running_mode=mp.tasks.vision.RunningMode.IMAGE,
            num_faces=1,
            min_face_detection_confidence=0.5,
            min_face_presence_confidence=0.5,
        )
        self._landmarker = mp.tasks.vision.FaceLandmarker.create_from_options(options)

    def close(self) -> None:
        """Release underlying model resources."""
        if self._landmarker is not None:
            self._landmarker.close()
            self._landmarker = None

    def analyze_frame(self, frame_bgr: np.ndarray, annotate: bool = False) -> PresenceResult:
        """Analyze a single BGR webcam frame in memory (never saved to disk)."""
        if self._landmarker is not None and self.detection_mode == "landmarker":
            return self._analyze_with_landmarker(frame_bgr, annotate=annotate)
        return self._analyze_with_haar(frame_bgr, annotate=annotate)

    def _analyze_with_landmarker(self, frame_bgr: np.ndarray, annotate: bool) -> PresenceResult:
        assert self._landmarker is not None
        height, width, _ = frame_bgr.shape
        rgb_frame = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        result = self._landmarker.detect(mp_image)

        if not result.face_landmarks:
            return PresenceResult(
                face_detected=False,
                is_studying=False,
                reason="No face detected",
                annotated_frame=frame_bgr.copy() if annotate else None,
            )

        landmarks = result.face_landmarks[0]
        image_points = np.array(
            [(landmarks[i].x * width, landmarks[i].y * height) for i in _LANDMARK_INDICES],
            dtype=np.float64,
        )

        focal_length = float(width)
        camera_matrix = np.array(
            [
                [focal_length, 0.0, width / 2.0],
                [0.0, focal_length, height / 2.0],
                [0.0, 0.0, 1.0],
            ],
            dtype=np.float64,
        )
        dist_coeffs = np.zeros((4, 1), dtype=np.float64)

        success, rot_vec, trans_vec = cv2.solvePnP(
            _FACE_3D_MODEL, image_points, camera_matrix, dist_coeffs, flags=cv2.SOLVEPNP_ITERATIVE
        )

        pitch = 0.0
        yaw = 0.0
        is_studying = True
        reason = "Studying (present)"

        if success:
            rot_mat, _ = cv2.Rodrigues(rot_vec)
            proj_mat = np.hstack((rot_mat, trans_vec))
            _, _, _, _, _, _, euler = cv2.decomposeProjectionMatrix(proj_mat)
            pitch = float(euler[0][0])
            yaw = float(euler[1][0])
            # Normalize pitch around 0 if wrapped near +-180
            if pitch > 90.0:
                pitch = 180.0 - pitch
            elif pitch < -90.0:
                pitch = -180.0 - pitch

            is_studying, reason = evaluate_head_pose(
                pitch=pitch,
                yaw=yaw,
                max_yaw_degrees=self.max_yaw_degrees,
                max_pitch_up_degrees=self.max_pitch_up_degrees,
                min_pitch_down_degrees=self.min_pitch_down_degrees,
            )

        out_frame = None
        if annotate:
            out_frame = frame_bgr.copy()
            color = (0, 200, 120) if is_studying else (0, 165, 255)
            for x, y in image_points:
                cv2.circle(out_frame, (int(x), int(y)), 3, color, -1)
            cv2.putText(
                out_frame,
                f"{reason}",
                (12, 28),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                color,
                2,
            )

        return PresenceResult(
            face_detected=True,
            is_studying=is_studying,
            reason=reason,
            yaw=yaw,
            pitch=pitch,
            annotated_frame=out_frame,
        )

    def _analyze_with_haar(self, frame_bgr: np.ndarray, annotate: bool) -> PresenceResult:
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        faces = self._haar.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(60, 60))
        detected = len(faces) > 0
        out_frame = None
        if annotate:
            out_frame = frame_bgr.copy()
            for x, y, w, h in faces:
                cv2.rectangle(out_frame, (x, y), (x + w, y + h), (0, 200, 120), 2)
        return PresenceResult(
            face_detected=detected,
            is_studying=detected,
            reason="Studying (present)" if detected else "No face detected",
            annotated_frame=out_frame,
        )
