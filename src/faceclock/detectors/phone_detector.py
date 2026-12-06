"""Fast local smartphone detector using YOLOv8n ONNX via OpenCV DNN."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from faceclock.detectors.presence import resolve_model_path

DEFAULT_YOLO_PATH = resolve_model_path("yolov8n.onnx")
_COCO_PERSON_CLASS_ID = 0
_COCO_CELL_PHONE_CLASS_ID = 67


@dataclass
class PhoneDetectionResult:
    """Result of running YOLOv8n cell-phone + person detection on a frame."""

    phone_detected: bool
    confidence: float
    box: tuple[int, int, int, int] | None = None  # (x, y, w, h) in frame coords
    person_detected: bool = False
    person_confidence: float = 0.0


class PhoneDetector:
    """Detects smartphones in webcam frames using YOLOv8n ONNX."""

    def __init__(
        self,
        model_path: Path = DEFAULT_YOLO_PATH,
        conf_threshold: float = 0.28,
    ) -> None:
        self.model_path = model_path
        self.conf_threshold = conf_threshold
        self._net: cv2.dnn.Net | None = None
        if self.model_path.exists():
            try:
                self._net = cv2.dnn.readNetFromONNX(str(self.model_path))
                self._net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
                self._net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
            except Exception:
                self._net = None

    @property
    def available(self) -> bool:
        return self._net is not None

    def detect_phone(self, frame_bgr: np.ndarray) -> PhoneDetectionResult:
        """Return whether a cell phone is visible in the frame."""
        if self._net is None:
            return PhoneDetectionResult(phone_detected=False, confidence=0.0)

        h, w = frame_bgr.shape[:2]
        blob = cv2.dnn.blobFromImage(
            frame_bgr,
            scalefactor=1.0 / 255.0,
            size=(640, 640),
            swapRB=True,
            crop=False,
        )
        self._net.setInput(blob)
        out = self._net.forward()  # Shape: (1, 84, 8400)

        preds = out[0]
        person_scores = preds[4 + _COCO_PERSON_CLASS_ID, :]
        person_conf = float(np.max(person_scores)) if person_scores.size else 0.0
        person_ok = person_conf >= 0.45

        phone_scores = preds[4 + _COCO_CELL_PHONE_CLASS_ID, :]
        best_idx = int(np.argmax(phone_scores))
        best_conf = float(phone_scores[best_idx])

        if best_conf < self.conf_threshold:
            return PhoneDetectionResult(
                phone_detected=False,
                confidence=best_conf,
                person_detected=person_ok,
                person_confidence=person_conf,
            )

        cx, cy, bw, bh = preds[0:4, best_idx]
        sx, sy = w / 640.0, h / 640.0
        x = max(0, int((cx - bw * 0.5) * sx))
        y = max(0, int((cy - bh * 0.5) * sy))
        box_w = max(1, int(bw * sx))
        box_h = max(1, int(bh * sy))
        if box_w < 14 or box_h < 14:
            return PhoneDetectionResult(
                phone_detected=False,
                confidence=best_conf,
                person_detected=person_ok,
                person_confidence=person_conf,
            )

        return PhoneDetectionResult(
            phone_detected=True,
            confidence=best_conf,
            box=(x, y, box_w, box_h),
            person_detected=person_ok,
            person_confidence=person_conf,
        )
