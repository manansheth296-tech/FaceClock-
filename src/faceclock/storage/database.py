"""SQLite session history, study snapshots, streaks, and CSV/Markdown export."""

from __future__ import annotations

import csv
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path


@dataclass
class StudySessionRecord:
    """Persisted summary of a completed study session."""

    id: int
    started_at: str
    ended_at: str
    active_study_seconds: float
    paused_away_seconds: float
    paused_blocked_seconds: float
    paused_manual_seconds: float
    subject: str = "General"


@dataclass
class StudySnapshotRecord:
    """Periodic local webcam snapshot captured during a session."""

    id: int
    session_id: int | None
    captured_at: str
    image_path: str
    state: str
    reason: str


@dataclass
class DailyStudyStat:
    """Aggregated study seconds for a single calendar day."""

    date_str: str
    active_seconds: float
    away_seconds: float
    blocked_seconds: float


class SessionDatabase:
    """Manages local SQLite storage of FaceClock study sessions and snapshots."""

    def __init__(self, db_path: Path = Path("faceclock_sessions.db")) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TEXT NOT NULL,
                ended_at TEXT NOT NULL,
                active_study_seconds REAL NOT NULL,
                paused_away_seconds REAL NOT NULL,
                paused_blocked_seconds REAL NOT NULL,
                paused_manual_seconds REAL NOT NULL,
                subject TEXT NOT NULL DEFAULT 'General'
            )
            """
        )
        cols = {
            r["name"] for r in self._conn.execute("PRAGMA table_info(sessions)").fetchall()
        }
        if "subject" not in cols:
            self._conn.execute(
                "ALTER TABLE sessions ADD COLUMN subject TEXT NOT NULL DEFAULT 'General'"
            )

        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER,
                captured_at TEXT NOT NULL,
                image_path TEXT NOT NULL,
                state TEXT NOT NULL,
                reason TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def save_session(
        self,
        started_at: datetime,
        ended_at: datetime,
        active_study_seconds: float,
        paused_away_seconds: float,
        paused_blocked_seconds: float,
        paused_manual_seconds: float,
        subject: str = "General",
    ) -> int:
        """Insert a completed study session and return its row ID."""
        cur = self._conn.execute(
            """
            INSERT INTO sessions (
                started_at,
                ended_at,
                active_study_seconds,
                paused_away_seconds,
                paused_blocked_seconds,
                paused_manual_seconds,
                subject
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                started_at.isoformat(timespec="seconds"),
                ended_at.isoformat(timespec="seconds"),
                round(active_study_seconds, 2),
                round(paused_away_seconds, 2),
                round(paused_blocked_seconds, 2),
                round(paused_manual_seconds, 2),
                subject or "General",
            ),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def save_snapshot(
        self,
        captured_at: datetime,
        image_path: str,
        state: str,
        reason: str,
        session_id: int | None = None,
    ) -> int:
        """Record a periodic study audit snapshot."""
        cur = self._conn.execute(
            """
            INSERT INTO snapshots (session_id, captured_at, image_path, state, reason)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                session_id,
                captured_at.isoformat(timespec="seconds"),
                image_path,
                state,
                reason,
            ),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def get_recent_snapshots(self, limit: int = 36) -> list[StudySnapshotRecord]:
        """Return recent study audit snapshots, newest first."""
        rows = self._conn.execute(
            """
            SELECT id, session_id, captured_at, image_path, state, reason
            FROM snapshots
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [
            StudySnapshotRecord(
                id=int(r["id"]),
                session_id=int(r["session_id"]) if r["session_id"] is not None else None,
                captured_at=str(r["captured_at"]),
                image_path=str(r["image_path"]),
                state=str(r["state"]),
                reason=str(r["reason"]),
            )
            for r in rows
        ]

    def get_today_study_seconds(self, today: datetime | None = None) -> float:
        """Return total active study seconds recorded on the given local date."""
        ref = today or datetime.now()
        date_prefix = ref.strftime("%Y-%m-%d")
        row = self._conn.execute(
            """
            SELECT COALESCE(SUM(active_study_seconds), 0.0) AS total
            FROM sessions
            WHERE started_at LIKE ?
            """,
            (f"{date_prefix}%",),
        ).fetchone()
        return float(row["total"]) if row is not None else 0.0

    def get_daily_stats(self, days: int = 7, today: datetime | None = None) -> list[DailyStudyStat]:
        """Return daily study totals for the last N days (oldest to newest)."""
        ref = (today or datetime.now()).date()
        start_date = ref - timedelta(days=days - 1)
        rows = self._conn.execute(
            """
            SELECT
                substr(started_at, 1, 10) AS day,
                COALESCE(SUM(active_study_seconds), 0.0) AS active_s,
                COALESCE(SUM(paused_away_seconds), 0.0) AS away_s,
                COALESCE(SUM(paused_blocked_seconds), 0.0) AS blocked_s
            FROM sessions
            WHERE substr(started_at, 1, 10) >= ?
            GROUP BY day
            """,
            (start_date.isoformat(),),
        ).fetchall()
        by_day = {str(r["day"]): r for r in rows}

        stats: list[DailyStudyStat] = []
        for offset in range(days):
            d = (start_date + timedelta(days=offset)).isoformat()
            row = by_day.get(d)
            stats.append(
                DailyStudyStat(
                    date_str=d,
                    active_seconds=float(row["active_s"]) if row else 0.0,
                    away_seconds=float(row["away_s"]) if row else 0.0,
                    blocked_seconds=float(row["blocked_s"]) if row else 0.0,
                )
            )
        return stats

    def get_streak_days(
        self,
        daily_goal_seconds: float = 0.0,
        today: datetime | None = None,
    ) -> int:
        """Count consecutive days meeting the study goal (or >60s if goal is 0)."""
        threshold = max(60.0, daily_goal_seconds) if daily_goal_seconds > 0 else 60.0
        rows = self._conn.execute(
            """
            SELECT substr(started_at, 1, 10) AS day, SUM(active_study_seconds) AS total
            FROM sessions
            GROUP BY day
            """
        ).fetchall()
        totals = {str(r["day"]): float(r["total"]) for r in rows}

        ref_date = (today or datetime.now()).date()
        streak = 0
        # Allow today to still be in progress if yesterday met the goal
        if totals.get(ref_date.isoformat(), 0.0) >= threshold:
            cursor = ref_date
        else:
            cursor = ref_date - timedelta(days=1)

        while totals.get(cursor.isoformat(), 0.0) >= threshold:
            streak += 1
            cursor -= timedelta(days=1)
        return streak

    def get_recent_sessions(self, limit: int = 10) -> list[StudySessionRecord]:
        """Return the most recent study sessions, newest first."""
        rows = self._conn.execute(
            """
            SELECT
                id,
                started_at,
                ended_at,
                active_study_seconds,
                paused_away_seconds,
                paused_blocked_seconds,
                paused_manual_seconds,
                subject
            FROM sessions
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [
            StudySessionRecord(
                id=int(r["id"]),
                started_at=str(r["started_at"]),
                ended_at=str(r["ended_at"]),
                active_study_seconds=float(r["active_study_seconds"]),
                paused_away_seconds=float(r["paused_away_seconds"]),
                paused_blocked_seconds=float(r["paused_blocked_seconds"]),
                paused_manual_seconds=float(r["paused_manual_seconds"]),
                subject=str(r["subject"]),
            )
            for r in rows
        ]

    def export_csv(self, output_path: Path) -> int:
        """Export all sessions to CSV and return the number of rows written."""
        sessions = self.get_recent_sessions(limit=10000)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "id",
                    "subject",
                    "started_at",
                    "ended_at",
                    "active_study_seconds",
                    "paused_away_seconds",
                    "paused_blocked_seconds",
                    "paused_manual_seconds",
                ]
            )
            for s in sessions:
                writer.writerow(
                    [
                        s.id,
                        s.subject,
                        s.started_at,
                        s.ended_at,
                        s.active_study_seconds,
                        s.paused_away_seconds,
                        s.paused_blocked_seconds,
                        s.paused_manual_seconds,
                    ]
                )
        return len(sessions)

    def export_markdown(self, output_path: Path) -> int:
        """Export all sessions to a Markdown table and return row count."""
        sessions = self.get_recent_sessions(limit=10000)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            "# FaceClock Study Log",
            "",
            "| ID | Subject | Started | Ended | Active (min) | Away (min) | Blocked (min) |",
            "|---:|:---|:---|:---|---:|---:|---:|",
        ]
        for s in sessions:
            lines.append(
                f"| {s.id} | {s.subject} | {s.started_at} | {s.ended_at} | "
                f"{s.active_study_seconds / 60:.1f} | {s.paused_away_seconds / 60:.1f} | "
                f"{s.paused_blocked_seconds / 60:.1f} |"
            )
        output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return len(sessions)

    def close(self) -> None:
        """Close the SQLite connection."""
        self._conn.close()
