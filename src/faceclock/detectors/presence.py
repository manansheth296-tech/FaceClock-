"""Local webcam presence and head-pose attention detector using MediaPipe + YuNet."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np


def resolve_model_path(filename: str) -> Path:
    """Locate a model file both in dev mode and inside a PyInstaller bundle."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "models" / filename
        if bundled.exists():
            return bundled
    repo_relative = Path(__file__).resolve().parents[3] / "models" / filename
    if repo_relative.exists():
        return repo_relative
    return Path("models") / filename


DEFAULT_MODEL_PATH = resolve_model_path("face_landmarker.task")
DEFAULT_YUNET_PATH = resolve_model_path("face_detection_yunet_2023mar.onnx")


@dataclass
class PresenceResult:
    """Result of evaluating a single camera frame."""

    face_detected: bool
    is_studying: bool
    reason: str
    yaw: float | None = None
    pitch: float | None = None
    ear: float | None = None
    eyes_closed: bool = False
    annotated_frame: np.ndarray | None = None


def evaluate_head_pose(
    pitch: float,
    yaw: float,
    max_yaw_degrees: float = 35.0,
    max_pitch_up_degrees: float = 25.0,
    min_pitch_down_degrees: float = -35.0,
    ear: float | None = None,
    min_ear: float = 0.14,
) -> tuple[bool, str]:
    """Determine whether head orientation and eye openness indicate desk/study attention."""
    if abs(yaw) > max_yaw_degrees:
        return False, f"Looking away (yaw {yaw:.0f}°)"
    if pitch > max_pitch_up_degrees:
        return False, f"Looking up (pitch {pitch:.0f}°)"
    if pitch < min_pitch_down_degrees:
        return False, f"Looking too far down (pitch {pitch:.0f}°)"
    if ear is not None and ear < min_ear:
        # Do NOT pause on closed eyes; instead trigger the wake-up alarm if sustained.
        return True, "Eyes closed (wake-up monitor)"
    return True, "Studying (attentive)"


class FacePresenceDetector:
    """Hybrid local detector: MediaPipe Face Landmarker (VIDEO mode) + OpenCV YuNet fallback."""

    def __init__(
        self,
        model_path: Path = DEFAULT_MODEL_PATH,
        yunet_path: Path = DEFAULT_YUNET_PATH,
        detection_mode: str = "landmarker",
        max_yaw_degrees: float = 35.0,
        max_pitch_up_degrees: float = 25.0,
        min_pitch_down_degrees: float = -35.0,
        min_eye_aspect_ratio: float = 0.14,
    ) -> None:
        self.model_path = model_path
        self.yunet_path = yunet_path
        self.detection_mode = detection_mode
        self.max_yaw_degrees = max_yaw_degrees
        self.max_pitch_up_degrees = max_pitch_up_degrees
        self.min_pitch_down_degrees = min_pitch_down_degrees
        self.min_eye_aspect_ratio = min_eye_aspect_ratio

        self._landmarker: mp.tasks.vision.FaceLandmarker | None = None
        self._yunet: cv2.FaceDetectorYN | None = None
        self._haar = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        self._last_timestamp_ms = 0
        self._init_models()

    def _init_models(self) -> None:
        if self.yunet_path.exists():
            try:
                self._yunet = cv2.FaceDetectorYN.create(
                    model=str(self.yunet_path),
                    config="",
                    input_size=(320, 240),
                    score_threshold=0.65,
                    nms_threshold=0.3,
                    top_k=5,
                )
            except Exception:
                self._yunet = None

        if self.detection_mode != "landmarker" or not self.model_path.exists():
            self._landmarker = None
            return

        try:
            options = mp.tasks.vision.FaceLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(self.model_path)),
                running_mode=mp.tasks.vision.RunningMode.VIDEO,
                num_faces=1,
                min_face_detection_confidence=0.55,
                min_face_presence_confidence=0.55,
                min_tracking_confidence=0.50,
            )
            self._landmarker = mp.tasks.vision.FaceLandmarker.create_from_options(options)
        except Exception:
            self._landmarker = None

    def close(self) -> None:
        """Release underlying model resources."""
        if self._landmarker is not None:
            self._landmarker.close()
            self._landmarker = None

    def analyze_frame(
        self,
        frame_bgr: np.ndarray,
        annotate: bool = False,
        timestamp_ms: int | None = None,
    ) -> PresenceResult:
        """Analyze a single BGR webcam frame in memory (never saved to disk)."""
        # Downscale for 4x faster AI inference while keeping full-res preview
        h, w = frame_bgr.shape[:2]
        if w > 320:
            scale = 320.0 / w
            ai_frame = cv2.resize(
                frame_bgr,
                (320, max(1, int(h * scale))),
                interpolation=cv2.INTER_LINEAR,
            )
        else:
            ai_frame = frame_bgr

        if self._landmarker is not None and self.detection_mode == "landmarker":
            res = self._analyze_with_landmarker(
                ai_frame,
                display_frame=frame_bgr if annotate else None,
                timestamp_ms=timestamp_ms,
            )
            if res.face_detected:
                return res
            # Fallback to YuNet when MediaPipe misses in dim light or at distance
            if self._yunet is not None:
                yunet_res = self._analyze_with_yunet(
                    ai_frame,
                    display_frame=frame_bgr if annotate else None,
                )
                if yunet_res.face_detected:
                    return yunet_res
            return res

        if self._yunet is not None:
            return self._analyze_with_yunet(
                ai_frame,
                display_frame=frame_bgr if annotate else None,
            )
        return self._analyze_with_haar(
            ai_frame,
            display_frame=frame_bgr if annotate else None,
        )

    def _next_timestamp_ms(self, timestamp_ms: int | None) -> int:
        if timestamp_ms is not None and timestamp_ms > self._last_timestamp_ms:
            self._last_timestamp_ms = timestamp_ms
        else:
            self._last_timestamp_ms += 33
        return self._last_timestamp_ms

    def _analyze_with_landmarker(
        self,
        frame_bgr: np.ndarray,
        display_frame: np.ndarray | None,
        timestamp_ms: int | None,
    ) -> PresenceResult:
        assert self._landmarker is not None
        rgb_frame = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        ts = self._next_timestamp_ms(timestamp_ms)
        result = self._landmarker.detect_for_video(mp_image, ts)

        if not result.face_landmarks:
            return PresenceResult(
                face_detected=False,
                is_studying=False,
                reason="No face detected",
                annotated_frame=display_frame.copy() if display_frame is not None else None,
            )

        lm = result.face_landmarks[0]
        # Key landmarks: 1=nose tip, 10=forehead, 152=chin, 33=left eye outer, 263=right eye outer
        nose = lm[1]
        forehead = lm[10]
        chin = lm[152]
        left_eye = lm[33]
        right_eye = lm[263]

        eye_mid_x = (left_eye.x + right_eye.x) * 0.5
        eye_mid_y = (left_eye.y + right_eye.y) * 0.5
        eye_dist = max(1e-4, abs(right_eye.x - left_eye.x))
        face_height = max(1e-4, abs(chin.y - forehead.y))

        # Geometric yaw & pitch (immune to Euler ±180° wrap-around)
        yaw = ((nose.x - eye_mid_x) / eye_dist) * 90.0
        nose_rel_y = (nose.y - eye_mid_y) / face_height
        pitch = (0.22 - nose_rel_y) * 140.0

        # Eye Aspect Ratio (EAR) using MediaPipe eyelid & corner landmarks
        l_open = abs(lm[159].y - lm[145].y) / max(1e-4, abs(lm[33].x - lm[133].x))
        r_open = abs(lm[386].y - lm[374].y) / max(1e-4, abs(lm[263].x - lm[362].x))
        ear = (l_open + r_open) * 0.5

        is_studying, reason = evaluate_head_pose(
            pitch=pitch,
            yaw=yaw,
            max_yaw_degrees=self.max_yaw_degrees,
            max_pitch_up_degrees=self.max_pitch_up_degrees,
            min_pitch_down_degrees=self.min_pitch_down_degrees,
            ear=ear,
            min_ear=self.min_eye_aspect_ratio,
        )

        out_frame = None
        if display_frame is not None:
            out_frame = display_frame.copy()
            dh, dw = out_frame.shape[:2]
            color = (16, 185, 129) if is_studying else (245, 158, 11)
            for idx in (1, 10, 152, 33, 263):
                pt = (int(lm[idx].x * dw), int(lm[idx].y * dh))
                cv2.circle(out_frame, pt, 4, color, -1)

        return PresenceResult(
            face_detected=True,
            is_studying=is_studying,
            reason=reason,
            yaw=yaw,
            pitch=pitch,
            ear=ear,
            eyes_closed=(ear < self.min_eye_aspect_ratio),
            annotated_frame=out_frame,
        )

    def _analyze_with_yunet(
        self,
        frame_bgr: np.ndarray,
        display_frame: np.ndarray | None,
    ) -> PresenceResult:
        assert self._yunet is not None
        h, w, _ = frame_bgr.shape
        self._yunet.setInputSize((w, h))
        _, faces = self._yunet.detect(frame_bgr)
        detected = faces is not None and len(faces) > 0

        out_frame = None
        if display_frame is not None:
            out_frame = display_frame.copy()
            if detected and faces is not None:
                dh, dw = out_frame.shape[:2]
                sx, sy = dw / w, dh / h
                x, y, bw, bh = faces[0][:4]
                cv2.rectangle(
                    out_frame,
                    (int(x * sx), int(y * sy)),
                    (int((x + bw) * sx), int((y + bh) * sy)),
                    (16, 185, 129),
                    2,
                )

        return PresenceResult(
            face_detected=detected,
            is_studying=detected,
            reason="Studying (present)" if detected else "No face detected",
            annotated_frame=out_frame,
        )

    def _analyze_with_haar(
        self,
        frame_bgr: np.ndarray,
        display_frame: np.ndarray | None,
    ) -> PresenceResult:
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        faces = self._haar.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(40, 40))
        detected = len(faces) > 0
        out_frame = None
        if display_frame is not None:
            out_frame = display_frame.copy()
            if detected:
                h, w = frame_bgr.shape[:2]
                dh, dw = out_frame.shape[:2]
                sx, sy = dw / w, dh / h
                for x, y, bw, bh in faces:
                    cv2.rectangle(
                        out_frame,
                        (int(x * sx), int(y * sy)),
                        (int((x + bw) * sx), int((y + bh) * sy)),
                        (16, 185, 129),
                        2,
                    )
        return PresenceResult(
            face_detected=detected,
            is_studying=detected,
            reason="Studying (present)" if detected else "No face detected",
            annotated_frame=out_frame,
        )
