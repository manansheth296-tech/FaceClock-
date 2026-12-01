"""Unit tests for head-pose attention evaluation and SQLite session storage."""

from datetime import datetime
from pathlib import Path

from faceclock.detectors.presence import evaluate_head_pose
from faceclock.storage.database import SessionDatabase


def test_evaluate_head_pose_thresholds() -> None:
    ok, _ = evaluate_head_pose(pitch=-15.0, yaw=10.0)
    assert ok is True

    ok_yaw, msg_yaw = evaluate_head_pose(pitch=0.0, yaw=45.0, max_yaw_degrees=35.0)
    assert ok_yaw is False
    assert "yaw" in msg_yaw.lower()

    ok_down, _ = evaluate_head_pose(pitch=-50.0, yaw=0.0, min_pitch_down_degrees=-35.0)
    assert ok_down is False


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
        )
        assert row_id >= 1
        assert db.get_today_study_seconds(today=now) == 2400.0
        recent = db.get_recent_sessions(limit=5)
        assert len(recent) == 1
        assert recent[0].active_study_seconds == 2400.0
    finally:
        db.close()
