"""SQLite session history and daily study statistics."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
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


class SessionDatabase:
    """Manages local SQLite storage of FaceClock study sessions."""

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
                paused_manual_seconds REAL NOT NULL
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
                paused_manual_seconds
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                started_at.isoformat(timespec="seconds"),
                ended_at.isoformat(timespec="seconds"),
                round(active_study_seconds, 2),
                round(paused_away_seconds, 2),
                round(paused_blocked_seconds, 2),
                round(paused_manual_seconds, 2),
            ),
        )
        self._conn.commit()
        return int(cur.lastrowid)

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
                paused_manual_seconds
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
            )
            for r in rows
        ]

    def close(self) -> None:
        """Close the SQLite connection."""
        self._conn.close()
