"""Qt controller coordinating webcam AI, snapshots, Pomodoro, blocking, and DB."""

from __future__ import annotations

import subprocess
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QObject, QThread, QTimer, Signal
from PySide6.QtGui import QImage

from faceclock.config import AppConfig
from faceclock.core.phone_cam_server import PhoneCamServer
from faceclock.core.state_machine import StudyState, StudyStateMachine
from faceclock.detectors.app_blocker import find_blocked_reason
from faceclock.detectors.phone_detector import DEFAULT_YOLO_PATH, PhoneDetector
from faceclock.detectors.pose_detector import DEFAULT_POSE_MODEL_PATH, PoseFallbackDetector
from faceclock.detectors.presence import DEFAULT_MODEL_PATH, FacePresenceDetector
from faceclock.detectors.vlm_checker import (
    check_frame_with_ollama,
    is_ollama_running,
    start_ollama_server,
)
from faceclock.storage.database import (
    SessionDatabase,
    StudySessionRecord,
    StudySnapshotRecord,
)


def format_duration(seconds: float) -> str:
    """Format seconds as HH:MM:SS."""
    total = max(0, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


@dataclass
class TimeStop:
    """A recorded lap/checkpoint during a study session."""

    index: int
    elapsed_seconds: float
    split_seconds: float
    label: str = ""


@dataclass
class UIStateSnapshot:
    """Immutable snapshot pushed to the UI on every tick."""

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
    ollama_status: str = "Off"
    pause_reason: str = ""
    can_add_time_back: bool = False
    can_allow_session: bool = False
    time_stops: tuple[TimeStop, ...] = ()
    target_stop_minutes: int = 0


def validate_ip_camera_url(url: str) -> tuple[bool, str]:
    """Validate an MJPEG/HTTP or RTSP phone camera stream URL."""
    from urllib.parse import urlparse

    cleaned = url.strip()
    if not cleaned:
        return False, "Enter a phone camera stream URL (e.g. http://192.168.1.42:8080/video)"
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
    # Detect bright, low-edge gradient placeholders (e.g. disconnected Phone Link virtual cam)
    small = cv2.resize(frame, (160, 120), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY) if small.ndim == 3 else small
    bright_ratio = float(np.mean(gray >= 235))
    mean_luma = float(np.mean(gray))
    lap_std = float(np.std(cv2.Laplacian(gray, cv2.CV_32F)))
    if (bright_ratio >= 0.45 and lap_std < 6.0) or (mean_luma >= 215.0 and lap_std < 8.0):
        return False
    return True


def effective_eye_alarm_seconds(base_seconds: float, pitch: float | None) -> float:
    """Scale eye-closure wake-up delay when looking down so reading doesn't false-alarm,
    while still catching nodding-off postures instead of disabling the alarm."""
    if pitch is not None and pitch < -12.0:
        return max(base_seconds * 2.0, base_seconds + 15.0)
    return base_seconds


def fuse_dual_camera_presence(
    primary_studying: bool,
    primary_reason: str,
    secondary_studying: bool | None,
    secondary_reason: str = "",
) -> tuple[bool, str]:
    """Fuse Primary + Secondary camera signals: OR-fusion for presence, pause on phone."""
    if secondary_studying is None:
        return primary_studying, primary_reason
    if "Phone detected" in primary_reason:
        return False, primary_reason
    if "Phone detected" in secondary_reason:
        return False, f"Cam 2: {secondary_reason}"
    if primary_studying:
        return True, primary_reason
    if secondary_studying:
        return True, f"Cam 2: {secondary_reason}"
    return False, f"{primary_reason} | Cam 2: {secondary_reason}"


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


class PresenceWorker(QThread):
    """Background thread running 24-30fps preview capture decoupled from adaptive AI inference."""

    presence_updated = Signal(bool, str, object)
    preview_ready = Signal(object)
    calibration_updated = Signal(object, object, object)
    eyes_closed_updated = Signal(bool)
    frame_captured = Signal(object)

    def __init__(
        self,
        config: AppConfig,
        parent: QObject | None = None,
        *,
        role: str = "primary",
        phone_cam_server: PhoneCamServer | None = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._role = role
        self._phone_cam_server = phone_cam_server
        self._running = True
        self._show_preview = config.show_camera_preview
        self._preview_target_size: tuple[int, int] = (480, 320)
        self._vlm_lock = threading.Lock()
        self._vlm_in_flight = False
        self._vlm_last_check = 0.0
        self._vlm_override: tuple[bool, str] | None = None
        self._latest_frame: np.ndarray | None = None
        self._frame_lock = threading.Lock()

    def set_show_preview(self, enabled: bool) -> None:
        self._show_preview = enabled

    def set_preview_size(self, width: int, height: int) -> None:
        if width >= 120 and height >= 90:
            self._preview_target_size = (width, height)

    def get_latest_frame(self) -> np.ndarray | None:
        with self._frame_lock:
            return None if self._latest_frame is None else self._latest_frame.copy()

    def stop_worker(self) -> None:
        self._running = False
        self.wait(2500)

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
        """Return False for failed reads, solid-black, or washed-out virtual-cam frames."""
        return is_valid_camera_frame(ok, frame)

    def _connect_with_timeout(
        self, source: int | str, timeout_seconds: float
    ) -> tuple[cv2.VideoCapture | None, np.ndarray | None]:
        deadline = time.monotonic() + max(1.0, timeout_seconds)
        cap: cv2.VideoCapture | None = None
        while self._running and time.monotonic() < deadline:
            if cap is None:
                cap = self._open_camera(source)
            if cap is not None:
                ok, frame = cap.read()
                if self._is_valid_frame(ok, frame):
                    return cap, frame
            time.sleep(0.2)
        if cap is not None:
            cap.release()
        return None, None

    def run(self) -> None:
        detector: FacePresenceDetector | None = None
        phone_detector: PhoneDetector | None = None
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
            if self._config.enable_phone_detector:
                phone_detector = PhoneDetector(
                    model_path=DEFAULT_YOLO_PATH,
                    conf_threshold=self._config.phone_confidence_threshold,
                )
            if self._config.enable_pose_fallback:
                pose_detector = PoseFallbackDetector(model_path=DEFAULT_POSE_MODEL_PATH)

            if self._role == "secondary":
                src_mode = self._config.secondary_camera_source
                usb_idx = self._config.secondary_camera_index
                ip_url = self._config.secondary_ip_camera_url
                allow_backup = False
            else:
                src_mode = self._config.camera_source_mode
                usb_idx = self._config.camera_index
                ip_url = self._config.ip_camera_url
                allow_backup = True

            primary_idx: int | str = usb_idx
            primary_label = f"Camera {primary_idx}"
            use_phone_cam = src_mode == "phone_cam" and self._phone_cam_server is not None
            if use_phone_cam:
                primary_label = "Phone Cam"
            elif src_mode == "ip_stream":
                ok_url, norm_url = validate_ip_camera_url(ip_url)
                if ok_url:
                    primary_idx = norm_url
                    primary_label = "Phone IP Cam"
            backup_idx = self._config.backup_camera_index
            timeout_s = max(1.0, self._config.camera_connect_timeout_seconds)

            self.presence_updated.emit(False, f"Connecting {primary_label}...", None)
            using_backup = False
            first_frame: np.ndarray | None = None
            if use_phone_cam and self._phone_cam_server is not None:
                deadline = time.monotonic() + timeout_s
                while self._running and time.monotonic() < deadline:
                    frm = self._phone_cam_server.get_latest_frame()
                    if self._is_valid_frame(frm is not None, frm):
                        first_frame = frm
                        break
                    time.sleep(0.15)
                if first_frame is None and allow_backup:
                    self.presence_updated.emit(
                        False,
                        f"{primary_label} waiting — switching to backup {backup_idx}...",
                        None,
                    )
                    cap, first_frame = self._connect_with_timeout(backup_idx, timeout_s)
                    using_backup = cap is not None
                    use_phone_cam = False
            else:
                cap, first_frame = self._connect_with_timeout(primary_idx, timeout_s)
                if cap is None and allow_backup and backup_idx != primary_idx:
                    self.presence_updated.emit(
                        False,
                        f"{primary_label} timed out — switching to backup {backup_idx}...",
                        None,
                    )
                    cap, first_frame = self._connect_with_timeout(backup_idx, timeout_s)
                    using_backup = cap is not None

            if cap is None and not use_phone_cam:
                self.presence_updated.emit(False, "Camera unavailable", None)
                return

            ai_step = 0
            last_is_studying = True
            last_reason = "Starting..."
            last_phone_box: tuple[int, int, int, int] | None = None
            last_phone_conf = 0.0
            phone_hold_ticks = 0
            last_person_detected = False
            last_person_conf = 0.0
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
                cap.release()
                self.presence_updated.emit(False, reason_msg, None)
                cap, pending_frame = self._connect_with_timeout(backup_idx, timeout_s)
                if cap is None:
                    self.presence_updated.emit(False, "Backup camera unavailable", None)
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
                elif use_phone_cam and self._phone_cam_server is not None:
                    frame = self._phone_cam_server.get_latest_frame()
                    ok = frame is not None
                else:
                    ok, frame = cap.read() if cap is not None else (False, None)

                if not self._is_valid_frame(ok, frame):
                    now_t = time.monotonic()
                    if failed_since is None:
                        failed_since = now_t
                    if (
                        allow_backup
                        and not using_backup
                        and not use_phone_cam
                        and backup_idx != primary_idx
                        and now_t - failed_since >= timeout_s
                    ):
                        if not _switch_to_backup(
                            f"Camera {primary_idx} disconnected — switching to backup {backup_idx}..."
                        ):
                            return
                        continue

                    self.presence_updated.emit(
                        False,
                        "Waiting for Phone Cam stream..." if use_phone_cam else "Camera reconnecting...",
                        None,
                    )
                    time.sleep(0.15)
                    continue

                failed_since = None

                # Detect frozen/static frames from Phone Link / Virtual Camera disconnects
                # and reuse the 64x48 thumbnail for instant low-power motion wake-up.
                curr_small_gray = cv2.cvtColor(cv2.resize(frame, (64, 48)), cv2.COLOR_BGR2GRAY)
                motion_diff = 0.0
                if prev_small_gray is not None:
                    motion_diff = float(np.mean(cv2.absdiff(curr_small_gray, prev_small_gray)))
                    if not using_backup and backup_idx != primary_idx:
                        now_t = time.monotonic()
                        if motion_diff < 0.25:
                            if frozen_since is None:
                                frozen_since = now_t
                            elif now_t - frozen_since >= timeout_s:
                                if not _switch_to_backup(
                                    f"Camera {primary_idx} frozen — switching to backup {backup_idx}..."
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
                with self._frame_lock:
                    self._latest_frame = frame

                now_t = time.monotonic()
                display_bgr = frame
                if now_t >= next_ai_at:
                    ai_step += 1
                    ts_ms = int(now_t * 1000)
                    prev_studying = last_is_studying

                    if phone_detector is not None and phone_detector.available and ai_step % 2 == 1:
                        p_res = phone_detector.detect_phone(frame)
                        last_person_detected = p_res.person_detected
                        last_person_conf = p_res.person_confidence
                        if p_res.phone_detected:
                            last_phone_box = p_res.box
                            last_phone_conf = p_res.confidence
                            phone_hold_ticks = 2
                        elif phone_hold_ticks > 0:
                            phone_hold_ticks -= 1
                        else:
                            last_phone_box = None
                            last_phone_conf = 0.0

                    result = detector.analyze_frame(
                        frame,
                        annotate=self._show_preview,
                        timestamp_ms=ts_ms,
                    )
                    last_is_studying = result.is_studying
                    last_reason = result.reason
                    self.calibration_updated.emit(result.yaw, result.pitch, result.ear)
                    self.eyes_closed_updated.emit(result.eyes_closed)

                    if not result.face_detected and last_phone_box is None:
                        if pose_detector is not None and pose_detector.available:
                            pose_res = pose_detector.analyze_frame(frame)
                            if pose_res.person_seated:
                                last_is_studying = True
                                last_reason = pose_res.reason
                        if not last_is_studying and last_person_detected:
                            last_is_studying = True
                            last_reason = f"Seated at desk (Person {last_person_conf:.0%})"

                    if last_phone_box is not None:
                        last_is_studying = False
                        last_reason = f"Phone detected ({last_phone_conf:.0%})"
                    elif using_backup:
                        last_reason = f"{last_reason} [Backup Cam]"

                    if (
                        self._config.enable_vlm_check
                        and result.face_detected
                        and last_is_studying
                    ):
                        self._maybe_trigger_vlm(frame)
                        with self._vlm_lock:
                            if self._vlm_override is not None:
                                v_ok, v_reason = self._vlm_override
                                if not v_ok:
                                    last_is_studying = False
                                last_reason = v_reason

                    if result.annotated_frame is not None:
                        display_bgr = result.annotated_frame

                    if (
                        self._config.enable_adaptive_low_power
                        and result.face_detected
                        and last_is_studying
                        and last_phone_box is None
                        and last_is_studying == prev_studying
                    ):
                        stable_ai_ticks += 1
                        low_power_active = stable_ai_ticks >= 12
                    else:
                        stable_ai_ticks = 0
                        low_power_active = False

                    next_ai_at = now_t + (slow_ai_dt if low_power_active else fast_ai_dt)
                    self.presence_updated.emit(last_is_studying, last_reason, None)

                if self._show_preview:
                    if last_phone_box is not None:
                        if display_bgr is frame:
                            display_bgr = frame.copy()
                        px, py, pw, ph = last_phone_box
                        cv2.rectangle(display_bgr, (px, py), (px + pw, py + ph), (171, 180, 255), 2)
                        cv2.putText(
                            display_bgr,
                            f"Phone {last_phone_conf:.0%}",
                            (px, max(16, py - 6)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.55,
                            (171, 180, 255),
                            2,
                        )
                    q_image = prescale_for_preview(display_bgr, self._preview_target_size)
                    self.preview_ready.emit(q_image)

                sleep_s = preview_dt - (time.monotonic() - loop_start)
                if sleep_s > 0.002:
                    time.sleep(sleep_s)
        except Exception as exc:
            self.presence_updated.emit(False, f"Camera error: {exc}", None)
        finally:
            if cap is not None:
                cap.release()
            if detector is not None:
                detector.close()
            if pose_detector is not None:
                pose_detector.close()

    def _maybe_trigger_vlm(self, frame_bgr: np.ndarray) -> None:
        now = time.monotonic()
        with self._vlm_lock:
            if self._vlm_in_flight:
                return
            if now - self._vlm_last_check < self._config.vlm_interval_seconds:
                return
            self._vlm_in_flight = True
            self._vlm_last_check = now

        frame_copy = frame_bgr.copy()

        def _worker() -> None:
            res = check_frame_with_ollama(
                frame_copy,
                model=self._config.vlm_model,
                endpoint=self._config.vlm_endpoint,
            )
            with self._vlm_lock:
                self._vlm_override = res
                self._vlm_in_flight = False

        threading.Thread(target=_worker, daemon=True).start()


class AppBlockerWorker(QThread):
    """Background thread polling running processes and window titles."""

    blocker_updated = Signal(object)

    def __init__(
        self,
        config: AppConfig,
        parent: QObject | None = None,
        *,
        role: str = "primary",
        phone_cam_server: PhoneCamServer | None = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._role = role
        self._phone_cam_server = phone_cam_server
        self._running = True
        self._lock = threading.Lock()
        self._session_allowed: set[str] = set()

    def set_session_allowed_titles(self, titles: set[str]) -> None:
        with self._lock:
            self._session_allowed = set(titles)

    def stop_worker(self) -> None:
        self._running = False
        self.wait(2500)

    def run(self) -> None:
        while self._running:
            with self._lock:
                allowed_session = tuple(self._session_allowed)
            reason = find_blocked_reason(
                blocked_processes=self._config.blocked_processes,
                blocked_window_keywords=self._config.blocked_window_keywords,
                check_all_visible_windows=self._config.check_all_visible_windows,
                allowed_window_keywords=self._config.allowed_window_keywords,
                session_allowed_titles=allowed_session,
            )
            self.blocker_updated.emit(reason)
            time.sleep(max(0.5, self._config.app_poll_interval_seconds))


class StudyController(QObject):
    """Coordinates detectors, state machine, snapshots, Pomodoro, and DB."""

    snapshot_changed = Signal(object)
    preview_frame_ready = Signal(object)
    secondary_preview_frame_ready = Signal(object)
    sessions_changed = Signal(list)
    snapshots_changed = Signal(list)
    calibration_updated = Signal(object, object, object)
    pomodoro_alert = Signal(str)
    distraction_nudge = Signal(str)
    ollama_status_changed = Signal(str)
    target_stop_reached = Signal(str)
    eye_wakeup_triggered = Signal(str)

    def __init__(
        self,
        config_path: Path = Path("faceclock_config.json"),
        db_path: Path = Path("faceclock_sessions.db"),
        snapshots_dir: Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.config_path = config_path
        self.config = AppConfig.load(config_path)
        self.db = SessionDatabase(db_path)
        self.snapshots_dir = snapshots_dir or (db_path.parent / "snapshots")
        self.machine = StudyStateMachine(
            away_grace_seconds=self.config.away_grace_seconds,
            return_confirm_seconds=self.config.return_confirm_seconds,
        )

        self._session_started_at: datetime | None = None
        self._is_studying = False
        self._ai_status = "Camera idle"
        self._blocked_reason: str | None = None
        self._today_saved_seconds = self.db.get_today_study_seconds()
        self.db.purge_old_snapshots(self.config.snapshot_retention_days)
        self._streak_days = self.db.get_streak_days(self.config.streak_minimum_minutes * 60.0)

        # Interval & pause telemetry tracking
        self._intervals: list[tuple[str, datetime, datetime]] = []
        self._current_interval_state: str | None = None
        self._current_interval_start: datetime | None = None
        self._last_yaw: float | None = None
        self._last_pitch: float | None = None
        self._last_ear: float | None = None
        self._last_pause_reason = ""
        self._session_allowed_windows: set[str] = set()
        self._last_pause_started_mono: float | None = None
        self._last_pause_was_blocked: bool = False
        self._last_unrecovered_pause: tuple[int | None, float, bool] | None = None

        # Study snapshots & nudges & Pomodoro
        self._last_snapshot_time = 0.0
        self._blocked_since: float | None = None
        self._nudge_sent_for_block = False
        self._seated_since: float | None = None
        self._eyes_closed = False
        self._eyes_closed_since: float | None = None
        self._last_eye_alarm_at = 0.0

        self._pomodoro_is_break = False
        self._pomodoro_phase_elapsed = 0.0
        self._last_pomo_tick = time.monotonic()
        self._time_stops = []
        self._target_stop_triggered = False

        self._time_stops: list[TimeStop] = []
        self._target_stop_minutes: int = 0
        self._target_stop_triggered: bool = False

        self._presence_worker: PresenceWorker | None = None
        self._secondary_worker: PresenceWorker | None = None
        self._blocker_worker: AppBlockerWorker | None = None
        self.phone_cam_server = PhoneCamServer(port=self.config.phone_cam_port)
        self._primary_studying: bool = True
        self._primary_reason: str = "Camera idle"
        self._secondary_studying: bool | None = None
        self._secondary_reason: str = ""
        self._ollama_proc: subprocess.Popen[bytes] | None = None
        self._ollama_status: str = (
            "Starting..." if self.config.enable_vlm_check else "Off"
        )

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(250)
        self._tick_timer.timeout.connect(self._on_tick)

        self._ollama_poll_timer = QTimer(self)
        self._ollama_poll_timer.setInterval(5000)
        self._ollama_poll_timer.timeout.connect(self._refresh_ollama_status_async)
        self._ollama_poll_timer.start()

        if self.config.enable_vlm_check:
            self._ensure_ollama_async()

        if self.config.auto_start_when_seated:
            self._start_standby_presence()

    def start_session(self) -> None:
        """Start a new study session and launch background detectors."""
        if self.machine.state != StudyState.IDLE:
            return
        self._session_started_at = datetime.now()
        self._intervals = []
        self._current_interval_state = StudyState.STUDYING.value
        self._current_interval_start = self._session_started_at
        self._last_pause_reason = ""
        self._session_allowed_windows.clear()
        self._last_pause_started_mono = None
        self._last_pause_was_blocked = False
        self._last_unrecovered_pause = None
        self._is_studying = True
        self._ai_status = "Starting camera..."
        self._blocked_reason = None
        self._last_snapshot_time = time.monotonic()
        self._blocked_since = None
        self._nudge_sent_for_block = False
        self._seated_since = None
        self._pomodoro_is_break = False
        self._pomodoro_phase_elapsed = 0.0
        self._last_pomo_tick = time.monotonic()
        self._time_stops = []
        self._target_stop_triggered = False

        self.machine.start(time.monotonic())
        self._ensure_workers_running()
        self._tick_timer.start()
        self._emit_snapshot()

    def pause_manual(self) -> None:
        self.machine.pause_manual(time.monotonic())
        self._emit_snapshot()

    def resume_manual(self) -> None:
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

    def add_time_back(self) -> float:
        """Recover the current or most recent false pause back into active study time."""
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
        """Temporarily allow the currently blocked window title for this study session."""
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

    def set_active_subject(self, subject: str) -> None:
        self.config.active_subject = subject or "General"
        self.config.save(self.config_path)
        self._emit_snapshot()

    def record_time_stop(self, label: str = "") -> TimeStop | None:
        """Record a timestamped study checkpoint (lap) during an active session."""
        if self.machine.state == StudyState.IDLE:
            return None
        elapsed = self.machine.counters.active_study_seconds
        prev_elapsed = self._time_stops[-1].elapsed_seconds if self._time_stops else 0.0
        split = max(0.0, elapsed - prev_elapsed)
        stop = TimeStop(
            index=len(self._time_stops) + 1,
            elapsed_seconds=elapsed,
            split_seconds=split,
            label=label.strip() or f"Stop #{len(self._time_stops) + 1}",
        )
        self._time_stops.append(stop)
        self._emit_snapshot()
        return stop

    def set_target_stop_minutes(self, minutes: int) -> None:
        """Set an auto-pause target duration in minutes (0 disables)."""
        self._target_stop_minutes = max(0, minutes)
        self._target_stop_triggered = False
        self._emit_snapshot()

    def stop_and_save(self) -> None:
        """Stop the current session, persist stats to SQLite, and stop workers."""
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
        self.db.purge_old_snapshots(self.config.snapshot_retention_days)
        self._streak_days = self.db.get_streak_days(self.config.streak_minimum_minutes * 60.0)
        self.sessions_changed.emit(self.get_recent_sessions())
        self.snapshots_changed.emit(self.get_recent_snapshots())
        self._emit_snapshot()

        if self.config.auto_start_when_seated:
            self._start_standby_presence()

    def set_show_preview(self, enabled: bool) -> None:
        self.config.show_camera_preview = enabled
        self.config.save(self.config_path)
        if self._presence_worker is not None:
            self._presence_worker.set_show_preview(enabled)
        if self._secondary_worker is not None:
            self._secondary_worker.set_show_preview(enabled)
        if not enabled:
            self.preview_frame_ready.emit(None)
            self.secondary_preview_frame_ready.emit(None)

    def set_preview_size(self, width: int, height: int) -> None:
        if self._presence_worker is not None:
            self._presence_worker.set_preview_size(width, height)
        if self._secondary_worker is not None:
            self._secondary_worker.set_preview_size(width, height)

    def ensure_phone_cam_server(self) -> str:
        """Start the embedded PhoneCamServer if not running and return its LAN URL."""
        return self.phone_cam_server.start()

    def apply_config(self, new_config: AppConfig) -> None:
        """Save updated config and apply thresholds/workers."""
        self.config = new_config
        self.config.save(self.config_path)
        self.machine.update_thresholds(
            away_grace_seconds=new_config.away_grace_seconds,
            return_confirm_seconds=new_config.return_confirm_seconds,
        )
        self._streak_days = self.db.get_streak_days(new_config.streak_minimum_minutes * 60.0)
        if new_config.enable_vlm_check:
            self._ollama_status = "Starting..."
            self._ensure_ollama_async()
        else:
            self._ollama_status = "Off"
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

    def get_recent_snapshots(self) -> list[StudySnapshotRecord]:
        return self.db.get_recent_snapshots(limit=40)

    def shutdown(self) -> None:
        """Cleanly stop workers, any spawned Ollama server, and close DB on exit."""
        if self.machine.state != StudyState.IDLE:
            self.stop_and_save()
        else:
            self._stop_workers()
        if self._ollama_proc is not None:
            try:
                self._ollama_proc.terminate()
            except OSError:
                pass
            self._ollama_proc = None
        self.phone_cam_server.stop()
        self.db.close()

    def _ensure_ollama_async(self) -> None:
        endpoint = self.config.vlm_endpoint

        def _boot() -> None:
            if is_ollama_running(endpoint):
                self._set_ollama_status(f"Connected ({self.config.vlm_model})")
                return
            self._set_ollama_status("Starting...")
            if self._ollama_proc is None or self._ollama_proc.poll() is not None:
                proc = start_ollama_server(endpoint)
                if proc is not None:
                    self._ollama_proc = proc
            for _ in range(10):
                time.sleep(0.5)
                if is_ollama_running(endpoint):
                    self._set_ollama_status(f"Connected ({self.config.vlm_model})")
                    return
            self._set_ollama_status("Offline")

        threading.Thread(target=_boot, daemon=True).start()

    def _refresh_ollama_status_async(self) -> None:
        if not self.config.enable_vlm_check:
            self._set_ollama_status("Off")
            return
        endpoint = self.config.vlm_endpoint
        model = self.config.vlm_model

        def _check() -> None:
            self._set_ollama_status(
                f"Connected ({model})" if is_ollama_running(endpoint) else "Offline"
            )

        threading.Thread(target=_check, daemon=True).start()

    def _set_ollama_status(self, status: str) -> None:
        self._ollama_status = status
        self.ollama_status_changed.emit(status)

    def _on_calibration(self, yaw: object, pitch: object, ear: object) -> None:
        self._last_yaw = float(yaw) if isinstance(yaw, (int, float)) else None
        self._last_pitch = float(pitch) if isinstance(pitch, (int, float)) else None
        self._last_ear = float(ear) if isinstance(ear, (int, float)) else None
        self.calibration_updated.emit(yaw, pitch, ear)

    def _needs_phone_cam_server(self) -> bool:
        return self.config.camera_source_mode == "phone_cam" or (
            self.config.enable_dual_camera
            and self.config.secondary_camera_source == "phone_cam"
        )

    def _start_standby_presence(self) -> None:
        if self._needs_phone_cam_server():
            self.phone_cam_server.start()
        if self._presence_worker is None:
            self._presence_worker = PresenceWorker(
                self.config,
                self,
                role="primary",
                phone_cam_server=self.phone_cam_server,
            )
            self._presence_worker.presence_updated.connect(self._on_presence_updated)
            self._presence_worker.preview_ready.connect(self.preview_frame_ready)
            self._presence_worker.calibration_updated.connect(self._on_calibration)
            self._presence_worker.eyes_closed_updated.connect(self._on_eyes_closed_updated)
            self._presence_worker.start()
        if self.config.enable_dual_camera and self._secondary_worker is None:
            self._secondary_studying = False
            self._secondary_reason = "Starting..."
            self._secondary_worker = PresenceWorker(
                self.config,
                self,
                role="secondary",
                phone_cam_server=self.phone_cam_server,
            )
            self._secondary_worker.presence_updated.connect(self._on_secondary_presence_updated)
            self._secondary_worker.preview_ready.connect(self.secondary_preview_frame_ready)
            self._secondary_worker.start()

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
        if self._secondary_worker is not None:
            self._secondary_worker.stop_worker()
            self._secondary_worker = None
        self._secondary_studying = None
        self._secondary_reason = ""
        if self._blocker_worker is not None:
            self._blocker_worker.stop_worker()
            self._blocker_worker = None

    def _on_secondary_presence_updated(self, is_studying: bool, reason: str, _img: object) -> None:
        self._secondary_studying = is_studying
        self._secondary_reason = reason
        self._is_studying, self._ai_status = fuse_dual_camera_presence(
            self._primary_studying,
            self._primary_reason,
            self._secondary_studying,
            self._secondary_reason,
        )

    def _on_presence_updated(self, is_studying: bool, reason: str, q_image: object) -> None:
        self._primary_studying = is_studying
        self._primary_reason = reason
        self._is_studying, self._ai_status = fuse_dual_camera_presence(
            self._primary_studying,
            self._primary_reason,
            self._secondary_studying if self.config.enable_dual_camera else None,
            self._secondary_reason,
        )
        if q_image is not None:
            self.preview_frame_ready.emit(q_image)

        # Hands-free auto-start when seated
        if self.machine.state == StudyState.IDLE and self.config.auto_start_when_seated:
            now = time.monotonic()
            if self._is_studying:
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

        # Distraction nudge after prolonged block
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

        # Eye-closed wake-up alarm (does NOT pause study timer)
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

        # Pomodoro timer progression
        dt_pomo = max(0.0, now - self._last_pomo_tick)
        self._last_pomo_tick = now
        if self.config.pomodoro_enabled:
            if self._pomodoro_is_break:
                self._pomodoro_phase_elapsed += dt_pomo
                target = max(60.0, self.config.pomodoro_break_minutes * 60.0)
                if self._pomodoro_phase_elapsed >= target:
                    self._pomodoro_is_break = False
                    self._pomodoro_phase_elapsed = 0.0
                    self.pomodoro_alert.emit("Break finished! Ready for the next study block.")
            elif new_state == StudyState.STUDYING:
                self._pomodoro_phase_elapsed += dt_pomo
                target = max(60.0, self.config.pomodoro_work_minutes * 60.0)
                if self._pomodoro_phase_elapsed >= target:
                    self._pomodoro_is_break = True
                    self._pomodoro_phase_elapsed = 0.0
                    self.pomodoro_alert.emit(
                        f"Great focus! Take a {self.config.pomodoro_break_minutes}-minute break."
                    )

        # Auto-pause when Target Time Stop is reached
        if (
            self._target_stop_minutes > 0
            and not self._target_stop_triggered
            and new_state == StudyState.STUDYING
            and self.machine.counters.active_study_seconds >= self._target_stop_minutes * 60.0
        ):
            self._target_stop_triggered = True
            self.record_time_stop(label=f"Target {self._target_stop_minutes}m")
            self.machine.pause_manual(now)
            self.target_stop_reached.emit(
                f"Target time stop reached ({self._target_stop_minutes}m). Timer paused!"
            )

        # Periodic or Pause-Only Study Snapshot Audit
        if self.config.enable_study_snapshots and self._presence_worker is not None:
            interval = max(10.0, self.config.snapshot_interval_seconds)
            state_changed_to_pause = (
                prev_state == StudyState.STUDYING
                and new_state in (StudyState.PAUSED_AWAY, StudyState.PAUSED_BLOCKED_APP)
            )
            should_capture = state_changed_to_pause or (
                not self.config.pause_only_snapshots and (now - self._last_snapshot_time >= interval)
            )
            if should_capture:
                self._capture_audit_snapshot(new_state)
                self._last_snapshot_time = now

        self._emit_snapshot()

    @staticmethod
    def _plain_pause_reason(raw_reason: str) -> str:
        low = raw_reason.lower()
        if "phone" in low:
            return "Phone detected"
        if "yaw" in low or "looking away" in low:
            return "Looking away"
        if "pitch" in low or "looking up" in low or "looking too far down" in low:
            return "Head angled away"
        if "no face" in low:
            return "Face out of view"
        if "disconnected" in low or "frozen" in low or "unavailable" in low:
            return "Camera disconnected"
        return raw_reason or "Away"

    def _capture_audit_snapshot(self, state: StudyState) -> None:
        frame = self._presence_worker.get_latest_frame() if self._presence_worker else None
        if frame is None:
            return
        ts = datetime.now()
        day_dir = self.snapshots_dir / ts.strftime("%Y-%m-%d")
        day_dir.mkdir(parents=True, exist_ok=True)
        pred_tag = "present" if state == StudyState.STUDYING else "away"
        img_path = day_dir / f"{ts.strftime('%H%M%S')}_{pred_tag}.jpg"

        h, w = frame.shape[:2]
        if w > 480:
            scale = 480.0 / w
            thumb = cv2.resize(frame, (480, max(1, int(h * scale))))
        else:
            thumb = frame

        if cv2.imwrite(str(img_path), thumb, [int(cv2.IMWRITE_JPEG_QUALITY), 75]):
            reason = (
                self.machine.blocked_reason
                if state == StudyState.PAUSED_BLOCKED_APP and self.machine.blocked_reason
                else self._ai_status
            )
            self.db.save_snapshot(
                captured_at=ts,
                image_path=str(img_path),
                state=state.value,
                reason=reason,
            )
            self.snapshots_changed.emit(self.get_recent_snapshots())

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
            ollama_status=self._ollama_status,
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
            target_stop_minutes=self._target_stop_minutes,
        )
        self.snapshot_changed.emit(snap)
