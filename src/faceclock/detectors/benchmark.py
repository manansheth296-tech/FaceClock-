"""Offline recorded-clip benchmark harness for false-pause rate and latency evaluation."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import cv2
import numpy as np

from faceclock.core.state_machine import StudyState, StudyStateMachine
from faceclock.detectors.presence import FacePresenceDetector


@dataclass(frozen=True)
class BenchmarkResult:
    """Summary metrics for a single recorded or synthetic benchmark clip."""

    clip_name: str
    expected_studying: bool
    total_frames: int
    false_pause_count: int
    false_pause_rate: float
    avg_inference_ms: float
    effective_fps: float
    first_pause_seconds: float | None = None
    first_resume_seconds: float | None = None


def evaluate_frame_sequence(
    frames: Iterable[np.ndarray],
    detector: FacePresenceDetector,
    *,
    expected_studying: bool = True,
    clip_name: str = "clip",
    fps: float = 10.0,
    away_grace_seconds: float = 8.0,
    return_confirm_seconds: float = 2.0,
) -> BenchmarkResult:
    """Evaluate a sequence of BGR frames through detector + StudyStateMachine."""
    dt = 1.0 / max(1.0, fps)
    machine = StudyStateMachine(
        away_grace_seconds=away_grace_seconds,
        return_confirm_seconds=return_confirm_seconds,
    )
    machine.start(now=0.0)

    total_frames = 0
    false_pause_frames = 0
    total_infer_s = 0.0
    first_pause_s: float | None = None
    first_resume_s: float | None = None
    prev_state = machine.state

    for idx, frame in enumerate(frames):
        t = idx * dt
        total_frames += 1
        t0 = time.perf_counter()
        res = detector.analyze_frame(frame, annotate=False, timestamp_ms=int(t * 1000))
        total_infer_s += time.perf_counter() - t0

        state = machine.tick(t, is_studying=res.is_studying, blocked_reason=None)
        if expected_studying and state == StudyState.PAUSED_AWAY:
            false_pause_frames += 1
        if prev_state == StudyState.STUDYING and state == StudyState.PAUSED_AWAY and first_pause_s is None:
            first_pause_s = t
        elif prev_state == StudyState.PAUSED_AWAY and state == StudyState.STUDYING and first_resume_s is None:
            first_resume_s = t
        prev_state = state

    avg_ms = (total_infer_s / total_frames * 1000.0) if total_frames > 0 else 0.0
    eff_fps = (total_frames / total_infer_s) if total_infer_s > 0 else 0.0
    false_rate = (false_pause_frames / total_frames) if total_frames > 0 else 0.0
    return BenchmarkResult(
        clip_name=clip_name,
        expected_studying=expected_studying,
        total_frames=total_frames,
        false_pause_count=false_pause_frames,
        false_pause_rate=false_rate,
        avg_inference_ms=avg_ms,
        effective_fps=eff_fps,
        first_pause_seconds=first_pause_s,
        first_resume_seconds=first_resume_s,
    )


def benchmark_video_file(
    video_path: Path,
    detector: FacePresenceDetector,
    *,
    expected_studying: bool = True,
    max_frames: int = 300,
) -> BenchmarkResult:
    """Run evaluate_frame_sequence on a recorded MP4/AVI clip."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open benchmark video: {video_path}")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 10.0)
    if fps <= 0:
        fps = 10.0

    frames: list[np.ndarray] = []
    try:
        while len(frames) < max_frames:
            ok, frame = cap.read()
            if not ok or frame is None:
                break
            frames.append(frame)
    finally:
        cap.release()

    return evaluate_frame_sequence(
        frames,
        detector,
        expected_studying=expected_studying,
        clip_name=video_path.name,
        fps=fps,
    )
