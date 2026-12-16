"""Unit tests for head-pose attention evaluation and SQLite session storage."""

from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

from faceclock.detectors.presence import FacePresenceDetector, evaluate_head_pose
from faceclock.storage.database import SessionDatabase


def test_evaluate_head_pose_thresholds() -> None:
    ok, _ = evaluate_head_pose(pitch=-15.0, yaw=10.0)
    assert ok is True

    ok_yaw, msg_yaw = evaluate_head_pose(pitch=0.0, yaw=45.0, max_yaw_degrees=35.0)
    assert ok_yaw is False
    assert "yaw" in msg_yaw.lower()

    ok_down, _ = evaluate_head_pose(pitch=-50.0, yaw=0.0, min_pitch_down_degrees=-35.0)
    assert ok_down is False

    ok_ear, msg_ear = evaluate_head_pose(pitch=0.0, yaw=0.0, ear=0.08, min_ear=0.14)
    assert ok_ear is True
    assert "eyes" in msg_ear.lower()


def test_detector_initializes_both_models_and_analyzes_frame() -> None:
    detector = FacePresenceDetector()
    try:
        assert detector._landmarker is not None
        assert detector._yunet is not None
        blank = np.zeros((240, 320, 3), dtype=np.uint8)
        res = detector.analyze_frame(blank, annotate=True, timestamp_ms=100)
        assert res.face_detected is False
        assert res.annotated_frame is not None
    finally:
        detector.close()


def test_session_database_save_and_today_total(tmp_path: Path) -> None:
    db_file = tmp_path / "test_sessions.db"
    db = SessionDatabase(db_file)
    try:
        now = datetime(2026, 12, 1, 10, 0, 0)
        end = datetime(2026, 12, 1, 10, 45, 0)
        row_id = db.save_session(
            started_at=now,
            ended_at=end,
            active_study_seconds=2400.0,
            paused_away_seconds=180.0,
            paused_blocked_seconds=120.0,
            paused_manual_seconds=0.0,
            subject="Coding",
        )
        assert row_id >= 1
        assert db.get_today_study_seconds(today=now) == 2400.0
        recent = db.get_recent_sessions(limit=5)
        assert len(recent) == 1
        assert recent[0].active_study_seconds == 2400.0
        assert recent[0].subject == "Coding"

        # Snapshots
        snap_id = db.save_snapshot(
            captured_at=now,
            image_path="snapshots/test.jpg",
            state="studying",
            reason="Studying (attentive)",
            session_id=row_id,
        )
        assert snap_id >= 1
        snaps = db.get_recent_snapshots(limit=5)
        assert len(snaps) == 1
        assert snaps[0].state == "studying"

        # Daily stats, streak, and CSV/Markdown export
        stats = db.get_daily_stats(days=7, today=now)
        assert len(stats) == 7
        assert stats[-1].active_seconds == 2400.0
        assert db.get_streak_days(daily_goal_seconds=1800.0, today=now) == 1

        csv_out = tmp_path / "export.csv"
        md_out = tmp_path / "export.md"
        assert db.export_csv(csv_out) == 1
        assert db.export_markdown(md_out) == 1
        assert "Coding" in csv_out.read_text(encoding="utf-8")
        assert "| 1 | Coding |" in md_out.read_text(encoding="utf-8")
    finally:
        db.close()


def test_presence_worker_is_valid_frame() -> None:
    from faceclock.core.controller import PresenceWorker

    black = np.zeros((480, 640, 3), dtype=np.uint8)
    assert PresenceWorker._is_valid_frame(None, True, black) is False  # type: ignore[arg-type]
    assert PresenceWorker._is_valid_frame(None, False, black) is False  # type: ignore[arg-type]
    assert PresenceWorker._is_valid_frame(None, True, None) is False  # type: ignore[arg-type]

    rng = np.random.default_rng(42)
    textured = rng.integers(20, 220, size=(480, 640, 3), dtype=np.uint8)
    assert PresenceWorker._is_valid_frame(None, True, textured) is True  # type: ignore[arg-type]


def test_overnight_session_splits_across_dates(tmp_path: Path) -> None:
    db = SessionDatabase(tmp_path / "overnight.db")
    try:
        dec3_night = datetime(2026, 12, 3, 22, 0, 0)
        dec4_morning = datetime(2026, 12, 4, 6, 0, 0)
        # 8h wall clock: 2h on Dec 3 (25%), 6h on Dec 4 (75%); 6h active -> 1.5h / 4.5h
        db.save_session(
            started_at=dec3_night,
            ended_at=dec4_morning,
            active_study_seconds=21600.0,
            paused_away_seconds=0.0,
            paused_blocked_seconds=0.0,
            paused_manual_seconds=0.0,
            subject="Overnight",
        )
        assert abs(db.get_today_study_seconds(today=dec3_night) - 5400.0) < 1.0
        assert abs(db.get_today_study_seconds(today=dec4_morning) - 16200.0) < 1.0
    finally:
        db.close()


def test_save_session_intervals_exact_midnight_split(tmp_path: Path) -> None:
    db = SessionDatabase(tmp_path / "intervals.db")
    try:
        t0 = datetime(2026, 12, 3, 23, 30, 0)
        midnight = datetime(2026, 12, 4, 0, 0, 0)
        t1 = datetime(2026, 12, 4, 0, 30, 0)
        session_id = db.save_session(
            started_at=t0,
            ended_at=t1,
            active_study_seconds=1800.0,
            paused_away_seconds=1800.0,
            paused_blocked_seconds=0.0,
            paused_manual_seconds=0.0,
            subject="Late Study",
        )
        db.save_session_intervals(
            session_id,
            [
                ("studying", t0, midnight),
                ("paused_away", midnight, t1),
            ],
        )
        assert abs(db.get_today_study_seconds(today=t0) - 1800.0) < 1.0
        assert abs(db.get_today_study_seconds(today=t1) - 0.0) < 1.0
    finally:
        db.close()


def test_streak_days_with_earned_freeze(tmp_path: Path) -> None:
    db = SessionDatabase(tmp_path / "streak.db")
    try:
        # 7 consecutive days (Dec 2..Dec 8) earn 1 freeze, skip Dec 9, study Dec 10 -> streak 8.
        for day in range(2, 9):
            start = datetime(2026, 12, day, 10, 0, 0)
            db.save_session(
                started_at=start,
                ended_at=start + timedelta(minutes=30),
                active_study_seconds=1800.0,
                paused_away_seconds=0.0,
                paused_blocked_seconds=0.0,
                paused_manual_seconds=0.0,
                subject="General",
            )
        dec10 = datetime(2026, 12, 10, 10, 0, 0)
        db.save_session(
            started_at=dec10,
            ended_at=dec10 + timedelta(minutes=30),
            active_study_seconds=1800.0,
            paused_away_seconds=0.0,
            paused_blocked_seconds=0.0,
            paused_manual_seconds=0.0,
            subject="General",
        )
        assert db.get_streak_days(daily_goal_seconds=1200.0, today=dec10) == 8
    finally:
        db.close()


def test_log_pause_event_and_delete_all_snapshots(tmp_path: Path) -> None:
    db = SessionDatabase(tmp_path / "audit.db")
    try:
        now = datetime(2026, 12, 6, 14, 0, 0)
        event_id = db.log_pause_event(
            occurred_at=now,
            reason="Looking away",
            yaw=42.5,
            pitch=-5.0,
            ear=0.28,
        )
        assert event_id > 0

        snap_file = tmp_path / "snap_away.jpg"
        snap_file.write_bytes(b"fake-jpg")
        db.save_snapshot(
            captured_at=now,
            image_path=str(snap_file),
            state="PAUSED_AWAY",
            reason="Looking away",
        )
        deleted = db.delete_all_snapshots()
        assert deleted == 1
        assert not snap_file.exists()
        assert db.get_recent_snapshots() == []
    finally:
        db.close()


def test_schema_version_meta_and_v1_upgrade(tmp_path: Path) -> None:
    import sqlite3

    fresh_db = SessionDatabase(tmp_path / "fresh.db")
    try:
        assert fresh_db.get_schema_version() == SessionDatabase.CURRENT_SCHEMA_VERSION
    finally:
        fresh_db.close()

    # Simulate an existing V1 database without a meta table or V2 tables
    v1_path = tmp_path / "legacy_v1.db"
    conn = sqlite3.connect(str(v1_path))
    conn.execute(
        """
        CREATE TABLE sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            started_at TEXT NOT NULL,
            ended_at TEXT NOT NULL,
            active_study_seconds REAL NOT NULL,
            paused_away_seconds REAL NOT NULL,
            paused_blocked_seconds REAL NOT NULL,
            paused_manual_seconds REAL NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER,
            captured_at TEXT NOT NULL,
            image_path TEXT NOT NULL,
            state TEXT NOT NULL,
            reason TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()

    upgraded = SessionDatabase(v1_path)
    try:
        assert upgraded.get_schema_version() == SessionDatabase.CURRENT_SCHEMA_VERSION
        tables = {
            r[0]
            for r in upgraded._conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert {"meta", "sessions", "snapshots", "session_intervals", "pause_events"} <= tables
        cols = {
            r["name"] for r in upgraded._conn.execute("PRAGMA table_info(sessions)").fetchall()
        }
        assert "subject" in cols
        upgraded.log_pause_event(datetime(2026, 12, 6, 15, 0), "Looking away", yaw=40.0)
        assert upgraded.mark_latest_pause_corrected(12.5) is True
        row = upgraded._conn.execute(
            "SELECT corrected, recovered_seconds FROM pause_events ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert int(row["corrected"]) == 1
        assert abs(float(row["recovered_seconds"]) - 12.5) < 0.01
    finally:
        upgraded.close()


def test_washed_out_virtual_cam_frame_rejected() -> None:
    from faceclock.core.controller import is_valid_camera_frame

    # Simulate Phone Link disconnected bright white-to-tan vertical gradient
    grad_col = np.linspace(255, 200, 480, dtype=np.uint8)[:, None]
    washed_out = np.repeat(grad_col, 640, axis=1)
    washed_out_bgr = np.stack([washed_out, washed_out, washed_out], axis=-1)
    assert is_valid_camera_frame(True, washed_out_bgr) is False

    rng = np.random.default_rng(7)
    real_like = rng.integers(30, 210, size=(480, 640, 3), dtype=np.uint8)
    assert is_valid_camera_frame(True, real_like) is True


def test_effective_eye_alarm_seconds_pitch_scaled() -> None:
    from faceclock.core.controller import effective_eye_alarm_seconds

    assert effective_eye_alarm_seconds(20.0, 0.0) == 20.0
    assert effective_eye_alarm_seconds(20.0, None) == 20.0
    assert effective_eye_alarm_seconds(20.0, -20.0) >= 35.0


def test_prescale_for_preview() -> None:
    from faceclock.core.controller import prescale_for_preview

    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    q_img = prescale_for_preview(frame, (320, 240))
    assert q_img.width() == 320
    assert q_img.height() == 240


def test_benchmark_harness_evaluates_sequence() -> None:
    from faceclock.detectors.benchmark import evaluate_frame_sequence
    from faceclock.detectors.presence import DEFAULT_MODEL_PATH

    detector = FacePresenceDetector(model_path=DEFAULT_MODEL_PATH, detection_mode="presence_only")
    try:
        frames = [np.zeros((240, 320, 3), dtype=np.uint8) for _ in range(5)]
        res = evaluate_frame_sequence(
            frames,
            detector,
            expected_studying=False,
            clip_name="away_synthetic",
            fps=5.0,
            away_grace_seconds=0.2,
            return_confirm_seconds=0.2,
        )
        assert res.total_frames == 5
        assert res.first_pause_seconds is not None
        assert res.avg_inference_ms >= 0.0
    finally:
        detector.close()


def test_calibration_thresholds_computation() -> None:
    from faceclock.config import AppConfig
    from faceclock.ui.calibration_dialog import compute_calibrated_thresholds

    cfg = AppConfig()
    max_yaw, min_pitch, min_ear = compute_calibrated_thresholds(
        main_samples=[(2.0, -3.0, 0.25)],
        monitor2_samples=[(38.0, -4.0, 0.24)],
        notebook_samples=[(4.0, -32.0, 0.15)],
        base_config=cfg,
    )
    assert max_yaw == 48.0
    assert min_pitch == -40.0
    assert abs(min_ear - 0.108) < 0.002


def test_validate_ip_camera_url() -> None:
    from faceclock.core.controller import validate_ip_camera_url

    ok, norm = validate_ip_camera_url("  http://192.168.1.42:8080/video  ")
    assert ok is True
    assert norm == "http://192.168.1.42:8080/video"

    ok_rtsp, norm_rtsp = validate_ip_camera_url("rtsp://192.168.1.10:554/stream")
    assert ok_rtsp is True
    assert norm_rtsp == "rtsp://192.168.1.10:554/stream"

    assert validate_ip_camera_url("")[0] is False
    assert validate_ip_camera_url("file:///C:/video.mp4")[0] is False
    assert validate_ip_camera_url("http://")[0] is False


def test_pose_fallback_detector_and_landmarks() -> None:
    from types import SimpleNamespace

    from faceclock.detectors.pose_detector import (
        PoseFallbackDetector,
        evaluate_pose_landmarks,
    )

    detector = PoseFallbackDetector()
    try:
        assert detector.available is True
        blank = np.zeros((240, 320, 3), dtype=np.uint8)
        res = detector.analyze_frame(blank)
        assert res.person_seated is False
    finally:
        detector.close()

    lms = [SimpleNamespace(x=0.5, y=0.5, visibility=0.9) for _ in range(13)]
    assert evaluate_pose_landmarks(lms).person_seated is True

    hidden_lms = [SimpleNamespace(x=0.5, y=0.5, visibility=0.1) for _ in range(13)]
    assert evaluate_pose_landmarks(hidden_lms).person_seated is False

    one_shoulder_lms = [SimpleNamespace(x=0.5, y=0.5, visibility=0.9) for _ in range(13)]
    one_shoulder_lms[12] = SimpleNamespace(x=0.5, y=0.5, visibility=0.05)
    assert evaluate_pose_landmarks(one_shoulder_lms).person_seated is False

    headless_lms = [SimpleNamespace(x=0.5, y=0.5, visibility=0.9) for _ in range(13)]
    for idx in (0, 7, 8):
        headless_lms[idx] = SimpleNamespace(x=0.5, y=0.5, visibility=0.05)
    assert evaluate_pose_landmarks(headless_lms).person_seated is False


def test_no_camera_prompt_guard_and_themed_dialogs(monkeypatch) -> None:
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from faceclock.config import AppConfig
    from faceclock.ui.glass_theme import THEMES
    from faceclock.ui.no_camera_dialog import NoCameraDialog, should_prompt_ip_camera

    app = QApplication.instance() or QApplication([])
    cfg = AppConfig()
    assert cfg.camera_index == 0
    assert cfg.backup_camera_index == 1

    assert should_prompt_ip_camera(cfg, local_camera_count=1) is False
    assert should_prompt_ip_camera(cfg, local_camera_count=0) is True
    cfg_ip = AppConfig(camera_source_mode="ip_stream", ip_camera_url="http://192.168.1.5:8080/video")
    assert should_prompt_ip_camera(cfg_ip, local_camera_count=0) is False

    for theme_name in THEMES:
        dlg = NoCameraDialog(AppConfig(theme=theme_name))
        assert dlg.windowTitle()
        dlg.close()
    app.processEvents()


def test_controller_start_pause_checkpoint_stop_end_to_end(tmp_path: Path) -> None:
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from faceclock.core.controller import StudyController
    from faceclock.core.state_machine import StudyState

    QApplication.instance() or QApplication([])
    ctrl = StudyController(
        config_path=tmp_path / "cfg.json",
        db_path=tmp_path / "sessions.db",
    )
    try:
        ctrl.start_session()
        assert ctrl.machine.state != StudyState.IDLE
        ctrl.pause_manual()
        assert ctrl.machine.state == StudyState.PAUSED_MANUAL
        ctrl.resume_manual()
        assert ctrl.machine.state != StudyState.PAUSED_MANUAL
        cp = ctrl.record_time_stop("Audit CP")
        assert cp is not None and cp.label == "Audit CP"
        ctrl.stop_and_save()
        assert ctrl.machine.state == StudyState.IDLE
    finally:
        ctrl.shutdown()
