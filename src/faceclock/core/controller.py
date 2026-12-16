"""Streamlined Version 4 study controller: single-cam + backup, 1fps adaptive AI, 28fps preview."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import cv2
import numpy as np
from PySide6.QtCore import QObject, QThread, QTimer, Signal
from PySide6.QtGui import QImage

from faceclock.config import AppConfig
from faceclock.core.state_machine import StudyState, StudyStateMachine
from faceclock.detectors.app_blocker import find_blocked_reason
from faceclock.detectors.pose_detector import DEFAULT_POSE_MODEL_PATH, PoseFallbackDetector
from faceclock.detectors.presence import DEFAULT_MODEL_PATH, FacePresenceDetector
from faceclock.storage.database import SessionDatabase, StudySessionRecord


def format_duration(seconds: float) -> str:
    """Format seconds as HH:MM:SS."""
    total = max(0, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def validate_ip_camera_url(url: str) -> tuple[bool, str]:
    """Validate an MJPEG/HTTP or RTSP camera stream URL."""
    cleaned = url.strip()
    if not cleaned:
        return False, "Enter a stream URL (e.g. http://192.168.1.42:8080/video)"
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https", "rtsp", "rtsps"):
        return False, "URL must start with http://, https://, rtsp://, or rtsps://"
    if not parsed.netloc:
        return False, "URL is missing a host/IP address"
    return True, cleaned


def is_valid_camera_frame(ok: bool, frame: np.ndarray | None) -> bool:
    """Return False for failed reads, solid-black frames, or washed-out virtual-cam placeholders."""
    if not ok or frame is None or frame.size == 0:
        return False
    if int(frame.max()) < 12 or float(np.std(frame)) < 2.0:
        return False
    small = cv2.resize(frame, (160, 120), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY) if small.ndim == 3 else small
    bright_ratio = float(np.mean(gray >= 235))
    mean_luma = float(np.mean(gray))
    lap_std = float(np.std(cv2.Laplacian(gray, cv2.CV_32F)))
    if (bright_ratio >= 0.45 and lap_std < 6.0) or (mean_luma >= 215.0 and lap_std < 8.0):
        return False
    return True


def effective_eye_alarm_seconds(base_seconds: float, pitch: float | None) -> float:
    """Scale eye-closure wake-up delay when looking down so reading doesn't false-alarm."""
    if pitch is not None and pitch < -12.0:
        return max(base_seconds * 2.0, base_seconds + 15.0)
    return base_seconds


def prescale_for_preview(frame_bgr: np.ndarray, target_size: tuple[int, int]) -> QImage:
    """Resize BGR frame to fit target_size off the GUI thread and return a detached QImage."""
    h, w = frame_bgr.shape[:2]
    max_w = max(160, int(target_size[0]))
    max_h = max(120, int(target_size[1]))
    if w > max_w or h > max_h:
        scale = min(max_w / w, max_h / h)
        new_w = max(2, int(w * scale))
        new_h = max(2, int(h * scale))
        resized = cv2.resize(frame_bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)
    else:
        resized = frame_bgr
    rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
    rh, rw, ch = rgb.shape
    return QImage(rgb.data, rw, rh, ch * rw, QImage.Format.Format_RGB888).copy()


@dataclass(frozen=True)
class TimeStop:
    """A timestamped checkpoint recorded during a study session."""

    label: str
    elapsed_seconds: float
    split_seconds: float


@dataclass(frozen=True)
class UIStateSnapshot:
    """Immutable UI snapshot emitted by StudyController."""

    state: StudyState
    active_seconds: float
    away_seconds: float
    blocked_seconds: float
    manual_seconds: float
    today_total_seconds: float
    daily_goal_seconds: float
    streak_days: int
    ai_status: str
    blocked_reason: str | None
    subject: str
    pomodoro_enabled: bool
    pomodoro_is_break: bool
    pomodoro_remaining_seconds: float
    pause_reason: str = ""
    can_add_time_back: bool = False
    can_allow_session: bool = False
    time_stops: tuple[TimeStop, ...] = ()


class PresenceWorker(QThread):
    """Background capture (~28 fps preview) decoupled from adaptive AI inference (1–6.5 fps)."""

    presence_updated = Signal(bool, str)
    preview_ready = Signal(object)
    calibration_updated = Signal(object, object, object)
    eyes_closed_updated = Signal(bool)

    def __init__(self, config: AppConfig, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._running = True
        self._show_preview = config.show_camera_preview
        self._preview_target_size: tuple[int, int] = (480, 320)

    def set_show_preview(self, enabled: bool) -> None:
        self._show_preview = enabled

    def set_preview_size(self, width: int, height: int) -> None:
        if width >= 120 and height >= 90:
            self._preview_target_size = (width, height)

    def stop_worker(self) -> None:
        self._running = False
        if not self.wait(3000):
            self.terminate()
            self.wait(500)

    def _open_camera(self, source: int | str) -> cv2.VideoCapture | None:
        if isinstance(source, str):
            for backend in (cv2.CAP_FFMPEG, cv2.CAP_ANY):
                cap = cv2.VideoCapture(source, backend)
                if cap.isOpened():
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    return cap
                cap.release()
            return None

        for backend in (cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY):
            cap = cv2.VideoCapture(source, backend)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                return cap
            cap.release()
        return None

    def _is_valid_frame(self, ok: bool, frame: np.ndarray | None) -> bool:
        return is_valid_camera_frame(ok, frame)

    def _connect_with_timeout(
        self, source: int | str, timeout_seconds: float
    ) -> tuple[cv2.VideoCapture | None, np.ndarray | None]:
        """Open camera and grab a valid first frame within a hard wall-clock timeout."""
        import threading

        timeout = max(1.0, float(timeout_seconds))
        deadline = time.monotonic() + timeout
        result: dict[str, object] = {"cap": None, "frame": None, "done": False}

        def _probe() -> None:
            cap: cv2.VideoCapture | None = None
            try:
                while self._running and time.monotonic() < deadline:
                    if cap is None:
                        cap = self._open_camera(source)
                    if cap is not None:
                        ok, frame = cap.read()
                        if self._is_valid_frame(ok, frame):
                            result["cap"] = cap
                            result["frame"] = frame
                            result["done"] = True
                            return
                    time.sleep(0.15)
            except Exception:
                pass
            if cap is not None:
                try:
                    cap.release()
                except Exception:
                    pass
            result["done"] = True

        t = threading.Thread(target=_probe, daemon=True)
        t.start()
        while not result["done"] and self._running:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            t.join(timeout=min(0.25, remaining))

        if result["cap"] is not None and result["frame"] is not None:
            return result["cap"], result["frame"]  # type: ignore[return-value]
        return None, None

    def run(self) -> None:
        detector: FacePresenceDetector | None = None
        pose_detector: PoseFallbackDetector | None = None
        cap: cv2.VideoCapture | None = None
        try:
            detector = FacePresenceDetector(
                model_path=DEFAULT_MODEL_PATH,
                detection_mode=self._config.detection_mode,
                max_yaw_degrees=self._config.max_yaw_degrees,
                max_pitch_up_degrees=self._config.max_pitch_up_degrees,
                min_pitch_down_degrees=self._config.min_pitch_down_degrees,
                min_eye_aspect_ratio=self._config.min_eye_aspect_ratio,
            )
            if self._config.enable_pose_fallback:
                pose_detector = PoseFallbackDetector(model_path=DEFAULT_POSE_MODEL_PATH)

            primary_src: int | str = self._config.camera_index
            primary_label = f"Camera {primary_src}"
            if self._config.camera_source_mode == "ip_stream":
                ok_url, norm_url = validate_ip_camera_url(self._config.ip_camera_url)
                if ok_url:
                    primary_src = norm_url
                    primary_label = "IP Camera"
            backup_idx = self._config.backup_camera_index
            timeout_s = max(1.0, self._config.camera_connect_timeout_seconds)

            self.presence_updated.emit(False, f"Connecting {primary_label}...")
            cap, first_frame = self._connect_with_timeout(primary_src, timeout_s)
            using_backup = False

            if cap is None and backup_idx != primary_src:
                self.presence_updated.emit(
                    False,
                    f"{primary_label} timed out — switching to backup {backup_idx}...",
                )
                cap, first_frame = self._connect_with_timeout(backup_idx, timeout_s)
                using_backup = cap is not None

            if cap is None:
                self.presence_updated.emit(False, "Camera unavailable")
                return

            last_is_studying = True
            last_reason = "Starting..."
            pending_frame = first_frame
            failed_since: float | None = None
            prev_small_gray: np.ndarray | None = None
            frozen_since: float | None = None

            preview_dt = 1.0 / max(10, min(30, int(self._config.preview_fps)))
            fast_ai_dt = 1.0 / max(2.0, float(self._config.ai_inference_fps))
            slow_ai_dt = 1.0 / max(0.5, float(self._config.low_power_fps))
            next_ai_at = 0.0
            stable_ai_ticks = 0
            low_power_active = False

            def _switch_to_backup(reason_msg: str) -> bool:
                nonlocal cap, pending_frame, using_backup, failed_since, prev_small_gray, frozen_since
                if cap is not None:
                    cap.release()
                self.presence_updated.emit(False, reason_msg)
                cap, pending_frame = self._connect_with_timeout(backup_idx, timeout_s)
                if cap is None:
                    self.presence_updated.emit(False, "Backup camera unavailable")
                    return False
                using_backup = True
                failed_since = None
                prev_small_gray = None
                frozen_since = None
                return True

            while self._running:
                loop_start = time.monotonic()
                if pending_frame is not None:
                    ok, frame = True, pending_frame
                    pending_frame = None
                else:
                    ok, frame = cap.read()

                if not self._is_valid_frame(ok, frame):
                    now_t = time.monotonic()
                    if failed_since is None:
                        failed_since = now_t
                    if (
                        not using_backup
                        and backup_idx != primary_src
                        and now_t - failed_since >= timeout_s
                    ):
                        if not _switch_to_backup(
                            f"{primary_label} disconnected — switching to backup {backup_idx}..."
                        ):
                            return
                        continue

                    self.presence_updated.emit(False, "Camera reconnecting...")
                    time.sleep(0.15)
                    continue

                failed_since = None

                curr_small_gray = cv2.cvtColor(cv2.resize(frame, (64, 48)), cv2.COLOR_BGR2GRAY)
                if prev_small_gray is not None:
                    motion_diff = float(np.mean(cv2.absdiff(curr_small_gray, prev_small_gray)))
                    if not using_backup and backup_idx != primary_src:
                        now_t = time.monotonic()
                        if motion_diff < 0.25:
                            if frozen_since is None:
                                frozen_since = now_t
                            elif now_t - frozen_since >= timeout_s:
                                if not _switch_to_backup(
                                    f"{primary_label} frozen — switching to backup {backup_idx}..."
                                ):
                                    return
                                continue
                        else:
                            frozen_since = None
                    if low_power_active and motion_diff > 6.0:
                        low_power_active = False
                        stable_ai_ticks = 0
                        next_ai_at = 0.0
                prev_small_gray = curr_small_gray

                frame = cv2.flip(frame, 1)
                now_t = time.monotonic()
                display_bgr = frame

                if now_t >= next_ai_at:
                    ts_ms = int(now_t * 1000)
                    prev_studying = last_is_studying

                    result = detector.analyze_frame(
                        frame,
                        annotate=self._show_preview,
                        timestamp_ms=ts_ms,
                    )
                    last_is_studying = result.is_studying
                    last_reason = result.reason
                    self.calibration_updated.emit(result.yaw, result.pitch, result.ear)
                    self.eyes_closed_updated.emit(result.eyes_closed)

                    if not result.face_detected and pose_detector is not None and pose_detector.available:
                        pose_res = pose_detector.analyze_frame(frame)
                        if pose_res.person_seated:
                            last_is_studying = True
                            last_reason = pose_res.reason

                    if using_backup:
                        last_reason = f"{last_reason} [Backup]"

                    if result.annotated_frame is not None:
                        display_bgr = result.annotated_frame

                    if (
                        self._config.enable_adaptive_low_power
                        and result.face_detected
                        and last_is_studying
                        and last_is_studying == prev_studying
                    ):
                        stable_ai_ticks += 1
                        low_power_active = stable_ai_ticks >= 12
                    else:
                        stable_ai_ticks = 0
                        low_power_active = False

                    next_ai_at = now_t + (slow_ai_dt if low_power_active else fast_ai_dt)
                    self.presence_updated.emit(last_is_studying, last_reason)

                if self._show_preview:
                    q_image = prescale_for_preview(display_bgr, self._preview_target_size)
                    self.preview_ready.emit(q_image)

                sleep_s = preview_dt - (time.monotonic() - loop_start)
                if sleep_s > 0.002:
                    time.sleep(sleep_s)
        except Exception as exc:
            self.presence_updated.emit(False, f"Camera error: {exc}")
        finally:
            if cap is not None:
                cap.release()
            if detector is not None:
                detector.close()
            if pose_detector is not None:
                pose_detector.close()


class AppBlockerWorker(QThread):
    """Background thread polling running processes and window titles."""

    blocker_updated = Signal(object)

    def __init__(self, config: AppConfig, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._running = True
        self._session_allowed: set[str] = set()

    def set_session_allowed_titles(self, titles: set[str]) -> None:
        self._session_allowed = set(titles)

    def stop_worker(self) -> None:
        self._running = False
        if not self.wait(3000):
            self.terminate()
            self.wait(500)

    def run(self) -> None:
        while self._running:
            reason = find_blocked_reason(
                blocked_processes=self._config.blocked_processes,
                blocked_window_keywords=self._config.blocked_window_keywords,
                check_all_visible_windows=self._config.check_all_visible_windows,
                allowed_window_keywords=self._config.allowed_window_keywords,
                session_allowed_titles=tuple(self._session_allowed),
            )
            self.blocker_updated.emit(reason)
            time.sleep(max(0.5, self._config.app_poll_interval_seconds))


class StudyController(QObject):
    """Coordinates camera presence, app blocker, state machine, Pomodoro, and SQLite."""

    snapshot_changed = Signal(object)
    preview_frame_ready = Signal(object)
    sessions_changed = Signal(list)
    calibration_updated = Signal(object, object, object)
    pomodoro_alert = Signal(str)
    distraction_nudge = Signal(str)
    eye_wakeup_triggered = Signal(str)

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
        self._is_studying = True
        self._ai_status = "Camera idle"
        self._blocked_reason: str | None = None
        self._today_saved_seconds = self.db.get_today_study_seconds()
        self._streak_days = self.db.get_streak_days(self.config.streak_minimum_minutes * 60.0)

        self._intervals: list[tuple[str, datetime, datetime]] = []
        self._current_interval_state: str | None = None
        self._current_interval_start: datetime | None = None
        self._last_yaw: float | None = None
        self._last_pitch: float | None = None
        self._last_ear: float | None = None
        self._last_pause_reason = ""
        self._session_allowed_windows: set[str] = set()
        self._last_pause_started_mono: float | None = None
        self._last_pause_was_blocked = False
        self._last_unrecovered_pause: tuple[int | None, float, bool] | None = None

        self._blocked_since: float | None = None
        self._nudge_sent_for_block = False
        self._seated_since: float | None = None
        self._eyes_closed = False
        self._eyes_closed_since: float | None = None
        self._last_eye_alarm_at = 0.0

        self._pomodoro_is_break = False
        self._pomodoro_paused = False
        self._pomodoro_phase_elapsed = 0.0
        self._last_pomo_tick = time.monotonic()
        self._time_stops: list[TimeStop] = []

        self._presence_worker: PresenceWorker | None = None
        self._blocker_worker: AppBlockerWorker | None = None

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(250)
        self._tick_timer.timeout.connect(self._on_tick)

        if self.config.auto_start_when_seated:
            self._start_standby_presence()

    def start_session(self) -> None:
        if self.machine.state != StudyState.IDLE:
            return
        self._session_started_at = datetime.now()
        self._intervals = []
        self._session_allowed_windows.clear()
        self._last_pause_started_mono = None
        self._last_pause_was_blocked = False
        self._last_unrecovered_pause = None

        standby_running = (
            self._presence_worker is not None and self._presence_worker.isRunning()
        )
        if not standby_running:
            self._is_studying = False
            self._ai_status = "Starting camera..."

        self._blocked_reason = find_blocked_reason(
            blocked_processes=self.config.blocked_processes,
            blocked_window_keywords=self.config.blocked_window_keywords,
            check_all_visible_windows=self.config.check_all_visible_windows,
            allowed_window_keywords=self.config.allowed_window_keywords,
            session_allowed_titles=(),
        )

        self._blocked_since = None
        self._nudge_sent_for_block = False
        self._seated_since = None
        self._pomodoro_is_break = False
        self._pomodoro_paused = False
        self._pomodoro_phase_elapsed = 0.0
        self._last_pomo_tick = time.monotonic()
        self._time_stops = []

        self.machine.start(
            time.monotonic(),
            initial_studying=self._is_studying,
            initial_blocked_reason=self._blocked_reason,
        )
        self._current_interval_state = self.machine.state.value
        self._current_interval_start = self._session_started_at
        if self.machine.state == StudyState.PAUSED_BLOCKED_APP:
            self._last_pause_reason = self.machine.blocked_reason or "Blocked app"
            self._last_pause_started_mono = time.monotonic()
            self._last_pause_was_blocked = True
        elif self.machine.state == StudyState.PAUSED_AWAY:
            self._last_pause_reason = (
                self._plain_pause_reason(self._ai_status)
                if standby_running
                else "Waiting for presence"
            )
            self._last_pause_started_mono = time.monotonic()
        else:
            self._last_pause_reason = ""

        self._ensure_workers_running()
        self._tick_timer.start()
        self._emit_snapshot()

    def pause_manual(self) -> None:
        self._pomodoro_paused = False
        self.machine.pause_manual(time.monotonic())
        self._emit_snapshot()

    def resume_manual(self) -> None:
        if self._pomodoro_is_break:
            self._pomodoro_is_break = False
            self._pomodoro_phase_elapsed = 0.0
        self._pomodoro_paused = False
        self.machine.resume_manual(time.monotonic())
        self._last_pomo_tick = time.monotonic()
        self._emit_snapshot()

    def toggle_pause(self) -> None:
        if self.machine.state == StudyState.IDLE:
            self.start_session()
        elif self.machine.state == StudyState.PAUSED_MANUAL:
            self.resume_manual()
        else:
            self.pause_manual()

    def set_active_subject(self, subject: str) -> None:
        self.config.active_subject = subject or "General"
        self.config.save(self.config_path)
        self._emit_snapshot()

    def record_time_stop(self, label: str = "") -> TimeStop | None:
        if self.machine.state == StudyState.IDLE:
            return None
        elapsed = self.machine.counters.active_study_seconds
        prev_total = self._time_stops[-1].elapsed_seconds if self._time_stops else 0.0
        stop = TimeStop(
            label=label.strip() or f"#{len(self._time_stops) + 1}",
            elapsed_seconds=elapsed,
            split_seconds=max(0.0, elapsed - prev_total),
        )
        self._time_stops.append(stop)
        self._emit_snapshot()
        return stop

    def add_time_back(self) -> float:
        now = time.monotonic()
        if (
            self.machine.state in (StudyState.PAUSED_AWAY, StudyState.PAUSED_BLOCKED_APP)
            and self._last_pause_started_mono is not None
        ):
            reclaim_s = max(0.0, now - self._last_pause_started_mono)
            reclaimed = self.machine.reclaim_pause_seconds(
                now, reclaim_s, from_blocked=self._last_pause_was_blocked
            )
            self._current_interval_state = StudyState.STUDYING.value
            self._last_pause_started_mono = None
            self._last_unrecovered_pause = None
            self._last_pause_reason = ""
            self.db.mark_latest_pause_corrected(reclaimed)
            self._emit_snapshot()
            return reclaimed

        if self._last_unrecovered_pause is not None and self.machine.state == StudyState.STUDYING:
            idx, dur, was_blocked = self._last_unrecovered_pause
            reclaimed = self.machine.reclaim_pause_seconds(now, dur, from_blocked=was_blocked)
            if idx is not None and 0 <= idx < len(self._intervals):
                _, s_dt, e_dt = self._intervals[idx]
                self._intervals[idx] = (StudyState.STUDYING.value, s_dt, e_dt)
            self._last_unrecovered_pause = None
            self.db.mark_latest_pause_corrected(reclaimed)
            self._emit_snapshot()
            return reclaimed
        return 0.0

    def allow_for_this_session(self) -> bool:
        reason = self.machine.blocked_reason or ""
        if not reason.startswith("Window: "):
            return False
        title = reason[len("Window: "):].strip()
        if not title:
            return False
        self._session_allowed_windows.add(title)
        if self._blocker_worker is not None:
            self._blocker_worker.set_session_allowed_titles(self._session_allowed_windows)
        self._blocked_reason = None
        self._on_tick()
        return True

    def stop_and_save(self) -> None:
        if self.machine.state == StudyState.IDLE:
            return
        self._tick_timer.stop()
        counters = self.machine.stop(time.monotonic())
        self._stop_workers()

        ended_at = datetime.now()
        if self._current_interval_state is not None and self._current_interval_start is not None:
            self._intervals.append((self._current_interval_state, self._current_interval_start, ended_at))
        self._current_interval_state = None
        self._current_interval_start = None

        started_at = self._session_started_at or ended_at
        if counters.total_elapsed_seconds >= 1.0:
            sid = self.db.save_session(
                started_at=started_at,
                ended_at=ended_at,
                active_study_seconds=counters.active_study_seconds,
                paused_away_seconds=counters.paused_away_seconds,
                paused_blocked_seconds=counters.paused_blocked_seconds,
                paused_manual_seconds=counters.paused_manual_seconds,
                subject=self.config.active_subject,
            )
            self.db.save_session_intervals(sid, self._intervals)

        self._intervals = []
        self._last_pause_reason = ""
        self._session_started_at = None
        self._ai_status = "Camera idle"
        self._blocked_reason = None
        self._today_saved_seconds = self.db.get_today_study_seconds()
        self._streak_days = self.db.get_streak_days(self.config.streak_minimum_minutes * 60.0)
        self.sessions_changed.emit(self.get_recent_sessions())
        self._emit_snapshot()

        if self.config.auto_start_when_seated:
            self._start_standby_presence()

    def set_show_preview(self, enabled: bool) -> None:
        self.config.show_camera_preview = enabled
        self.config.save(self.config_path)
        if self._presence_worker is not None:
            self._presence_worker.set_show_preview(enabled)
        if not enabled:
            self.preview_frame_ready.emit(None)

    def set_preview_size(self, width: int, height: int) -> None:
        if self._presence_worker is not None:
            self._presence_worker.set_preview_size(width, height)

    def apply_config(self, new_config: AppConfig) -> None:
        old = self.config
        self.config = new_config
        self.config.save(self.config_path)
        self.machine.update_thresholds(
            away_grace_seconds=new_config.away_grace_seconds,
            return_confirm_seconds=new_config.return_confirm_seconds,
        )
        self._streak_days = self.db.get_streak_days(new_config.streak_minimum_minutes * 60.0)

        cam_ai_changed = any(
            getattr(old, k) != getattr(new_config, k)
            for k in (
                "camera_source_mode",
                "ip_camera_url",
                "camera_index",
                "backup_camera_index",
                "detection_mode",
                "enable_pose_fallback",
                "max_yaw_degrees",
                "max_pitch_up_degrees",
                "min_pitch_down_degrees",
                "min_eye_aspect_ratio",
                "enable_adaptive_low_power",
                "preview_fps",
                "auto_start_when_seated",
            )
        )
        if cam_ai_changed or self._presence_worker is None:
            if self.machine.state != StudyState.IDLE:
                self._stop_workers()
                self._ensure_workers_running()
            elif self.config.auto_start_when_seated:
                self._start_standby_presence()
            else:
                self._stop_workers()
        self._emit_snapshot()

    def get_recent_sessions(self) -> list[StudySessionRecord]:
        return self.db.get_recent_sessions(limit=12)

    def shutdown(self) -> None:
        if self.machine.state != StudyState.IDLE:
            self.stop_and_save()
        else:
            self._stop_workers()
        self.db.close()

    def _on_calibration(self, yaw: object, pitch: object, ear: object) -> None:
        self._last_yaw = float(yaw) if isinstance(yaw, (int, float)) else None
        self._last_pitch = float(pitch) if isinstance(pitch, (int, float)) else None
        self._last_ear = float(ear) if isinstance(ear, (int, float)) else None
        self.calibration_updated.emit(yaw, pitch, ear)

    def _start_standby_presence(self) -> None:
        if self._presence_worker is None:
            self._presence_worker = PresenceWorker(self.config, self)
            self._presence_worker.presence_updated.connect(self._on_presence_updated)
            self._presence_worker.preview_ready.connect(self.preview_frame_ready)
            self._presence_worker.calibration_updated.connect(self._on_calibration)
            self._presence_worker.eyes_closed_updated.connect(self._on_eyes_closed_updated)
            self._presence_worker.start()

    def _ensure_workers_running(self) -> None:
        self._start_standby_presence()
        if self._blocker_worker is None:
            self._blocker_worker = AppBlockerWorker(self.config, self)
            self._blocker_worker.set_session_allowed_titles(self._session_allowed_windows)
            self._blocker_worker.blocker_updated.connect(self._on_blocker_updated)
            self._blocker_worker.start()

    def _stop_workers(self) -> None:
        if self._presence_worker is not None:
            self._presence_worker.stop_worker()
            self._presence_worker = None
        if self._blocker_worker is not None:
            self._blocker_worker.stop_worker()
            self._blocker_worker = None

    def _on_presence_updated(self, is_studying: bool, reason: str) -> None:
        self._is_studying = is_studying
        self._ai_status = reason

        if self.machine.state == StudyState.IDLE and self.config.auto_start_when_seated:
            now = time.monotonic()
            if is_studying:
                if self._seated_since is None:
                    self._seated_since = now
                elif now - self._seated_since >= self.config.auto_start_confirm_seconds:
                    self._seated_since = None
                    self.start_session()
            else:
                self._seated_since = None

    def _on_eyes_closed_updated(self, closed: bool) -> None:
        self._eyes_closed = closed
        if not closed:
            self._eyes_closed_since = None

    def _on_blocker_updated(self, reason: object) -> None:
        self._blocked_reason = reason if isinstance(reason, str) and reason else None

    @staticmethod
    def _plain_pause_reason(raw_reason: str) -> str:
        low = raw_reason.lower()
        if "yaw" in low or "looking away" in low:
            return "Looking away"
        if "pitch" in low or "looking up" in low or "looking too far down" in low:
            return "Head angled away"
        if "no face" in low:
            return "Face out of view"
        if "unavailable" in low or "disconnected" in low or "error" in low:
            return "Camera disconnected"
        return raw_reason or "Away"

    def _on_tick(self) -> None:
        now = time.monotonic()
        prev_state = self.machine.state
        new_state = self.machine.tick(
            now=now,
            is_studying=self._is_studying,
            blocked_reason=self._blocked_reason,
        )

        if new_state != prev_state:
            wall_now = datetime.now()
            prev_interval_idx: int | None = None
            prev_dur = 0.0
            if self._current_interval_state is not None and self._current_interval_start is not None:
                prev_dur = max(0.0, (wall_now - self._current_interval_start).total_seconds())
                self._intervals.append((self._current_interval_state, self._current_interval_start, wall_now))
                prev_interval_idx = len(self._intervals) - 1
            self._current_interval_state = new_state.value
            self._current_interval_start = wall_now

            if new_state == StudyState.PAUSED_AWAY:
                self._last_pause_started_mono = now
                self._last_pause_was_blocked = False
                self._last_pause_reason = self._plain_pause_reason(self._ai_status)
                self.db.log_pause_event(
                    occurred_at=wall_now,
                    reason=self._ai_status,
                    yaw=self._last_yaw,
                    pitch=self._last_pitch,
                    ear=self._last_ear,
                )
            elif new_state == StudyState.PAUSED_BLOCKED_APP:
                self._last_pause_started_mono = now
                self._last_pause_was_blocked = True
                blk = self.machine.blocked_reason or "Blocked app"
                self._last_pause_reason = blk
                self.db.log_pause_event(
                    occurred_at=wall_now,
                    reason=blk,
                    yaw=self._last_yaw,
                    pitch=self._last_pitch,
                    ear=self._last_ear,
                )
            elif new_state == StudyState.PAUSED_MANUAL:
                self._last_pause_started_mono = None
                self._last_pause_reason = "Paused manually"
            elif new_state == StudyState.STUDYING:
                if prev_state in (StudyState.PAUSED_AWAY, StudyState.PAUSED_BLOCKED_APP) and prev_dur > 0.0:
                    self._last_unrecovered_pause = (
                        prev_interval_idx,
                        prev_dur,
                        prev_state == StudyState.PAUSED_BLOCKED_APP,
                    )
                self._last_pause_started_mono = None
                self._last_pause_reason = ""

        if new_state == StudyState.PAUSED_BLOCKED_APP:
            if self._blocked_since is None:
                self._blocked_since = now
                self._nudge_sent_for_block = False
            elif (
                not self._nudge_sent_for_block
                and now - self._blocked_since >= self.config.distraction_nudge_seconds
            ):
                self._nudge_sent_for_block = True
                self.distraction_nudge.emit(
                    f"Focus paused — close {self.machine.blocked_reason or 'distraction'} to resume."
                )
        else:
            self._blocked_since = None
            self._nudge_sent_for_block = False

        if (
            self.config.enable_eye_wakeup_alarm
            and new_state == StudyState.STUDYING
            and self._eyes_closed
        ):
            if self._eyes_closed_since is None:
                self._eyes_closed_since = now
            elif (
                now
                - self._eyes_closed_since
                >= effective_eye_alarm_seconds(
                    self.config.eye_closed_alarm_seconds, self._last_pitch
                )
                and now - self._last_eye_alarm_at >= 6.0
            ):
                self._last_eye_alarm_at = now
                mins_txt = f"{int(now - self._eyes_closed_since)}s"
                self.eye_wakeup_triggered.emit(f"Wake up! Eyes closed for {mins_txt}")
        elif not self._eyes_closed:
            self._eyes_closed_since = None

        dt_pomo = max(0.0, now - self._last_pomo_tick)
        self._last_pomo_tick = now
        if self.config.pomodoro_enabled:
            if self._pomodoro_is_break:
                self._pomodoro_phase_elapsed += dt_pomo
                target = max(60.0, self.config.pomodoro_break_minutes * 60.0)
                if self._pomodoro_phase_elapsed >= target:
                    self._pomodoro_is_break = False
                    self._pomodoro_phase_elapsed = 0.0
                    if self._pomodoro_paused:
                        self._pomodoro_paused = False
                        self._last_pause_reason = ""
                        self.machine.resume_manual(now)
                    self.pomodoro_alert.emit("Break finished! Ready for the next study block.")
            elif new_state == StudyState.STUDYING:
                self._pomodoro_phase_elapsed += dt_pomo
                target = max(60.0, self.config.pomodoro_work_minutes * 60.0)
                if self._pomodoro_phase_elapsed >= target:
                    self._pomodoro_is_break = True
                    self._pomodoro_paused = True
                    self._pomodoro_phase_elapsed = 0.0
                    self.machine.pause_manual(now)
                    self._last_pause_reason = "Pomodoro break"
                    self.pomodoro_alert.emit(
                        f"Great focus! Take a {self.config.pomodoro_break_minutes}-minute break."
                    )

        self._emit_snapshot()

    def _emit_snapshot(self) -> None:
        c = self.machine.counters
        pomo_target = (
            self.config.pomodoro_break_minutes * 60.0
            if self._pomodoro_is_break
            else self.config.pomodoro_work_minutes * 60.0
        )
        snap = UIStateSnapshot(
            state=self.machine.state,
            active_seconds=c.active_study_seconds,
            away_seconds=c.paused_away_seconds,
            blocked_seconds=c.paused_blocked_seconds,
            manual_seconds=c.paused_manual_seconds,
            today_total_seconds=self._today_saved_seconds + c.active_study_seconds,
            daily_goal_seconds=max(0.0, self.config.daily_goal_minutes * 60.0),
            streak_days=self._streak_days,
            ai_status=self._ai_status,
            blocked_reason=self.machine.blocked_reason,
            subject=self.config.active_subject,
            pomodoro_enabled=self.config.pomodoro_enabled,
            pomodoro_is_break=self._pomodoro_is_break,
            pomodoro_remaining_seconds=max(0.0, pomo_target - self._pomodoro_phase_elapsed),
            pause_reason=self._last_pause_reason,
            can_add_time_back=(
                self.machine.state in (StudyState.PAUSED_AWAY, StudyState.PAUSED_BLOCKED_APP)
                or (
                    self.machine.state == StudyState.STUDYING
                    and self._last_unrecovered_pause is not None
                )
            ),
            can_allow_session=(
                self.machine.state == StudyState.PAUSED_BLOCKED_APP
                and bool(self.machine.blocked_reason)
                and str(self.machine.blocked_reason).startswith("Window: ")
            ),
            time_stops=tuple(self._time_stops),
        )
        self.snapshot_changed.emit(snap)
