"""Qt controller coordinating webcam AI detection, app blocking, timer, and database."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import cv2
from PySide6.QtCore import QObject, QThread, QTimer, Signal
from PySide6.QtGui import QImage

from faceclock.config import AppConfig
from faceclock.core.state_machine import StudyState, StudyStateMachine
from faceclock.detectors.app_blocker import find_blocked_reason
from faceclock.detectors.presence import DEFAULT_MODEL_PATH, FacePresenceDetector
from faceclock.storage.database import SessionDatabase, StudySessionRecord


def format_duration(seconds: float) -> str:
    """Format seconds as HH:MM:SS."""
    total = max(0, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


@dataclass
class UIStateSnapshot:
    """Immutable snapshot pushed to the UI on every tick."""

    state: StudyState
    active_seconds: float
    away_seconds: float
    blocked_seconds: float
    manual_seconds: float
    today_total_seconds: float
    ai_status: str
    blocked_reason: str | None


class PresenceWorker(QThread):
    """Background thread running local webcam capture + MediaPipe Face Landmarker."""

    presence_updated = Signal(bool, str, object)

    def __init__(self, config: AppConfig, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._running = True
        self._show_preview = config.show_camera_preview

    def set_show_preview(self, enabled: bool) -> None:
        self._show_preview = enabled

    def stop_worker(self) -> None:
        self._running = False
        self.wait(2500)

    def run(self) -> None:
        detector = FacePresenceDetector(
            model_path=DEFAULT_MODEL_PATH,
            detection_mode=self._config.detection_mode,
            max_yaw_degrees=self._config.max_yaw_degrees,
            max_pitch_up_degrees=self._config.max_pitch_up_degrees,
            min_pitch_down_degrees=self._config.min_pitch_down_degrees,
        )
        cap = cv2.VideoCapture(self._config.camera_index, cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap = cv2.VideoCapture(self._config.camera_index)

        if not cap.isOpened():
            self.presence_updated.emit(False, "Camera unavailable", None)
            detector.close()
            return

        try:
            while self._running:
                ok, frame = cap.read()
                if not ok:
                    self.presence_updated.emit(False, "Camera read failed", None)
                    time.sleep(self._config.poll_interval_seconds)
                    continue

                frame = cv2.flip(frame, 1)
                result = detector.analyze_frame(frame, annotate=self._show_preview)

                q_image = None
                if self._show_preview and result.annotated_frame is not None:
                    rgb = cv2.cvtColor(result.annotated_frame, cv2.COLOR_BGR2RGB)
                    h, w, ch = rgb.shape
                    q_image = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()

                self.presence_updated.emit(result.is_studying, result.reason, q_image)
                time.sleep(max(0.1, self._config.poll_interval_seconds))
        finally:
            cap.release()
            detector.close()


class AppBlockerWorker(QThread):
    """Background thread polling running processes and window titles."""

    blocker_updated = Signal(object)

    def __init__(self, config: AppConfig, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._running = True

    def stop_worker(self) -> None:
        self._running = False
        self.wait(2500)

    def run(self) -> None:
        while self._running:
            reason = find_blocked_reason(
                blocked_processes=self._config.blocked_processes,
                blocked_window_keywords=self._config.blocked_window_keywords,
                check_all_visible_windows=self._config.check_all_visible_windows,
            )
            self.blocker_updated.emit(reason)
            time.sleep(max(0.5, self._config.app_poll_interval_seconds))


class StudyController(QObject):
    """Coordinates detectors, state machine, persistence, and UI updates."""

    snapshot_changed = Signal(object)
    preview_frame_ready = Signal(object)
    sessions_changed = Signal(list)

    def __init__(
        self,
        config_path: Path = Path("faceclock_config.json"),
        db_path: Path = Path("faceclock_sessions.db"),
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.config_path = config_path
        self.config = AppConfig.load(config_path)
        self.db = SessionDatabase(db_path)
        self.machine = StudyStateMachine(
            away_grace_seconds=self.config.away_grace_seconds,
            return_confirm_seconds=self.config.return_confirm_seconds,
        )

        self._session_started_at: datetime | None = None
        self._is_studying = False
        self._ai_status = "Camera idle"
        self._blocked_reason: str | None = None

        self._presence_worker: PresenceWorker | None = None
        self._blocker_worker: AppBlockerWorker | None = None

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(250)
        self._tick_timer.timeout.connect(self._on_tick)

    def start_session(self) -> None:
        """Start a new study session and launch background detectors."""
        if self.machine.state != StudyState.IDLE:
            return
        self._session_started_at = datetime.now()
        self._is_studying = True
        self._ai_status = "Starting camera..."
        self._blocked_reason = None
        self.machine.start(time.monotonic())
        self._start_workers()
        self._tick_timer.start()
        self._emit_snapshot()

    def pause_manual(self) -> None:
        self.machine.pause_manual(time.monotonic())
        self._emit_snapshot()

    def resume_manual(self) -> None:
        self.machine.resume_manual(time.monotonic())
        self._emit_snapshot()

    def stop_and_save(self) -> None:
        """Stop the current session, persist stats to SQLite, and stop workers."""
        if self.machine.state == StudyState.IDLE:
            return
        self._tick_timer.stop()
        counters = self.machine.stop(time.monotonic())
        self._stop_workers()

        ended_at = datetime.now()
        started_at = self._session_started_at or ended_at
        if counters.total_elapsed_seconds >= 1.0:
            self.db.save_session(
                started_at=started_at,
                ended_at=ended_at,
                active_study_seconds=counters.active_study_seconds,
                paused_away_seconds=counters.paused_away_seconds,
                paused_blocked_seconds=counters.paused_blocked_seconds,
                paused_manual_seconds=counters.paused_manual_seconds,
            )

        self._session_started_at = None
        self._ai_status = "Camera idle"
        self._blocked_reason = None
        self.sessions_changed.emit(self.get_recent_sessions())
        self._emit_snapshot()

    def set_show_preview(self, enabled: bool) -> None:
        self.config.show_camera_preview = enabled
        self.config.save(self.config_path)
        if self._presence_worker is not None:
            self._presence_worker.set_show_preview(enabled)
        if not enabled:
            self.preview_frame_ready.emit(None)

    def apply_config(self, new_config: AppConfig) -> None:
        """Save updated config and apply thresholds/workers."""
        self.config = new_config
        self.config.save(self.config_path)
        self.machine.update_thresholds(
            away_grace_seconds=new_config.away_grace_seconds,
            return_confirm_seconds=new_config.return_confirm_seconds,
        )
        if self.machine.state != StudyState.IDLE:
            self._stop_workers()
            self._start_workers()
        self._emit_snapshot()

    def get_recent_sessions(self) -> list[StudySessionRecord]:
        return self.db.get_recent_sessions(limit=8)

    def shutdown(self) -> None:
        """Cleanly stop workers and close database on app exit."""
        if self.machine.state != StudyState.IDLE:
            self.stop_and_save()
        else:
            self._stop_workers()
        self.db.close()

    def _start_workers(self) -> None:
        self._presence_worker = PresenceWorker(self.config, self)
        self._presence_worker.presence_updated.connect(self._on_presence_updated)
        self._presence_worker.start()

        self._blocker_worker = AppBlockerWorker(self.config, self)
        self._blocker_worker.blocker_updated.connect(self._on_blocker_updated)
        self._blocker_worker.start()

    def _stop_workers(self) -> None:
        if self._presence_worker is not None:
            self._presence_worker.stop_worker()
            self._presence_worker = None
        if self._blocker_worker is not None:
            self._blocker_worker.stop_worker()
            self._blocker_worker = None

    def _on_presence_updated(self, is_studying: bool, reason: str, q_image: object) -> None:
        self._is_studying = is_studying
        self._ai_status = reason
        if q_image is not None:
            self.preview_frame_ready.emit(q_image)

    def _on_blocker_updated(self, reason: object) -> None:
        self._blocked_reason = reason if isinstance(reason, str) and reason else None

    def _on_tick(self) -> None:
        self.machine.tick(
            now=time.monotonic(),
            is_studying=self._is_studying,
            blocked_reason=self._blocked_reason,
        )
        self._emit_snapshot()

    def _emit_snapshot(self) -> None:
        today_saved = self.db.get_today_study_seconds()
        c = self.machine.counters
        snap = UIStateSnapshot(
            state=self.machine.state,
            active_seconds=c.active_study_seconds,
            away_seconds=c.paused_away_seconds,
            blocked_seconds=c.paused_blocked_seconds,
            manual_seconds=c.paused_manual_seconds,
            today_total_seconds=today_saved + c.active_study_seconds,
            ai_status=self._ai_status,
            blocked_reason=self.machine.blocked_reason,
        )
        self.snapshot_changed.emit(snap)
