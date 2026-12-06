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

    CURRENT_SCHEMA_VERSION = 3

    def __init__(self, db_path: Path = Path("faceclock_sessions.db")) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def get_schema_version(self) -> int:
        """Return the current persisted SQLite schema version from the meta table."""
        row = self._conn.execute(
            "SELECT value FROM meta WHERE key = 'schema_version'"
        ).fetchone()
        return int(row["value"]) if row is not None else 0

    def _set_schema_version(self, version: int) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO meta (key, value) VALUES ('schema_version', ?)",
            (str(version),),
        )

    def _init_schema(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        version = self.get_schema_version()
        if version == 0:
            has_sessions = self._conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sessions'"
            ).fetchone()
            if has_sessions is not None:
                version = 1

        if version < 1:
            self._migrate_to_v1()
            version = 1
            self._set_schema_version(version)

        if version < 2:
            self._migrate_to_v2()
            version = 2
            self._set_schema_version(version)

        if version < 3:
            self._migrate_to_v3()
            version = 3
            self._set_schema_version(version)

        self._conn.commit()

    def _migrate_to_v1(self) -> None:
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

    def _migrate_to_v2(self) -> None:
        cols = {
            r["name"] for r in self._conn.execute("PRAGMA table_info(sessions)").fetchall()
        }
        if "subject" not in cols:
            self._conn.execute(
                "ALTER TABLE sessions ADD COLUMN subject TEXT NOT NULL DEFAULT 'General'"
            )

        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS session_intervals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                state TEXT NOT NULL,
                started_at TEXT NOT NULL,
                ended_at TEXT NOT NULL
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pause_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER,
                occurred_at TEXT NOT NULL,
                reason TEXT NOT NULL,
                yaw REAL,
                pitch REAL,
                ear REAL,
                corrected INTEGER NOT NULL DEFAULT 0
            )
            """
        )

    def _migrate_to_v3(self) -> None:
        cols = {
            r["name"] for r in self._conn.execute("PRAGMA table_info(pause_events)").fetchall()
        }
        if "recovered_seconds" not in cols:
            self._conn.execute(
                "ALTER TABLE pause_events ADD COLUMN recovered_seconds REAL NOT NULL DEFAULT 0.0"
            )

    def mark_latest_pause_corrected(self, recovered_seconds: float) -> bool:
        """Mark the most recent pause_events row as user-corrected."""
        row = self._conn.execute(
            "SELECT id FROM pause_events ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if row is None:
            return False
        self._conn.execute(
            "UPDATE pause_events SET corrected = 1, recovered_seconds = ? WHERE id = ?",
            (max(0.0, float(recovered_seconds)), int(row["id"])),
        )
        self._conn.commit()
        return True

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

    @staticmethod
    def _split_session_across_days(
        started_at_iso: str,
        ended_at_iso: str,
        active_s: float,
        away_s: float,
        blocked_s: float,
    ) -> dict[str, tuple[float, float, float]]:
        """Proportionally split a session across each calendar date it spans."""
        try:
            start_dt = datetime.fromisoformat(started_at_iso)
            end_dt = datetime.fromisoformat(ended_at_iso)
        except ValueError:
            day = started_at_iso[:10]
            return {day: (active_s, away_s, blocked_s)}

        if end_dt <= start_dt or start_dt.date() == end_dt.date():
            day = start_dt.date().isoformat()
            return {day: (active_s, away_s, blocked_s)}

        total_wall = (end_dt - start_dt).total_seconds()
        if total_wall <= 0:
            day = start_dt.date().isoformat()
            return {day: (active_s, away_s, blocked_s)}

        result: dict[str, tuple[float, float, float]] = {}
        cursor = start_dt
        while cursor.date() <= end_dt.date():
            next_midnight = datetime.combine(cursor.date() + timedelta(days=1), datetime.min.time())
            slice_end = min(end_dt, next_midnight)
            frac = max(0.0, (slice_end - cursor).total_seconds() / total_wall)
            result[cursor.date().isoformat()] = (
                active_s * frac,
                away_s * frac,
                blocked_s * frac,
            )
            if slice_end >= end_dt:
                break
            cursor = next_midnight
        return result

    def save_session_intervals(
        self,
        session_id: int,
        intervals: list[tuple[str, datetime, datetime]],
    ) -> None:
        """Persist exact timestamped state intervals for a completed session."""
        if not intervals:
            return
        self._conn.executemany(
            """
            INSERT INTO session_intervals (session_id, state, started_at, ended_at)
            VALUES (?, ?, ?, ?)
            """,
            [
                (
                    session_id,
                    state,
                    s_dt.isoformat(timespec="seconds"),
                    e_dt.isoformat(timespec="seconds"),
                )
                for state, s_dt, e_dt in intervals
                if e_dt > s_dt
            ],
        )
        self._conn.commit()

    def log_pause_event(
        self,
        occurred_at: datetime,
        reason: str,
        yaw: float | None = None,
        pitch: float | None = None,
        ear: float | None = None,
        session_id: int | None = None,
    ) -> int:
        """Log a pause event with measured head-pose/EAR telemetry for threshold tuning."""
        cur = self._conn.execute(
            """
            INSERT INTO pause_events (session_id, occurred_at, reason, yaw, pitch, ear, corrected)
            VALUES (?, ?, ?, ?, ?, ?, 0)
            """,
            (
                session_id,
                occurred_at.isoformat(timespec="seconds"),
                reason,
                yaw,
                pitch,
                ear,
            ),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def purge_old_snapshots(self, retention_days: int) -> int:
        """Delete snapshot records and local image files older than retention_days."""
        if retention_days <= 0:
            return 0
        cutoff = (datetime.now() - timedelta(days=retention_days)).isoformat(timespec="seconds")
        rows = self._conn.execute(
            "SELECT id, image_path FROM snapshots WHERE captured_at < ?",
            (cutoff,),
        ).fetchall()
        for r in rows:
            try:
                p = Path(str(r["image_path"]))
                if p.is_file():
                    p.unlink()
            except OSError:
                pass
        if rows:
            self._conn.execute("DELETE FROM snapshots WHERE captured_at < ?", (cutoff,))
            self._conn.commit()
        return len(rows)

    def delete_all_snapshots(self) -> int:
        """Delete all stored study audit snapshots and their image files."""
        rows = self._conn.execute("SELECT image_path FROM snapshots").fetchall()
        for r in rows:
            try:
                p = Path(str(r["image_path"]))
                if p.is_file():
                    p.unlink()
            except OSError:
                pass
        self._conn.execute("DELETE FROM snapshots")
        self._conn.commit()
        return len(rows)

    def _aggregate_by_day(self) -> dict[str, tuple[float, float, float]]:
        totals: dict[str, tuple[float, float, float]] = {}

        # Prefer exact timestamped intervals when available for a session
        interval_rows = self._conn.execute(
            "SELECT session_id, state, started_at, ended_at FROM session_intervals"
        ).fetchall()
        sessions_with_intervals: set[int] = set()
        for r in interval_rows:
            sid = int(r["session_id"])
            sessions_with_intervals.add(sid)
            state = str(r["state"]).lower()
            try:
                s_dt = datetime.fromisoformat(str(r["started_at"]))
                e_dt = datetime.fromisoformat(str(r["ended_at"]))
            except ValueError:
                continue
            if e_dt <= s_dt:
                continue
            cursor = s_dt
            while cursor.date() <= e_dt.date():
                next_mid = datetime.combine(cursor.date() + timedelta(days=1), datetime.min.time())
                slice_end = min(e_dt, next_mid)
                secs = max(0.0, (slice_end - cursor).total_seconds())
                day = cursor.date().isoformat()
                p_act, p_awy, p_blk = totals.get(day, (0.0, 0.0, 0.0))
                if state == "studying":
                    p_act += secs
                elif state == "paused_away":
                    p_awy += secs
                elif state == "paused_blocked_app":
                    p_blk += secs
                totals[day] = (p_act, p_awy, p_blk)
                if slice_end >= e_dt:
                    break
                cursor = next_mid

        # Fallback for legacy V1 sessions that have no rows in session_intervals
        rows = self._conn.execute(
            """
            SELECT id, started_at, ended_at, active_study_seconds, paused_away_seconds, paused_blocked_seconds
            FROM sessions
            """
        ).fetchall()
        for r in rows:
            if int(r["id"]) in sessions_with_intervals:
                continue
            parts = self._split_session_across_days(
                str(r["started_at"]),
                str(r["ended_at"]),
                float(r["active_study_seconds"]),
                float(r["paused_away_seconds"]),
                float(r["paused_blocked_seconds"]),
            )
            for day, (act, awy, blk) in parts.items():
                p_act, p_awy, p_blk = totals.get(day, (0.0, 0.0, 0.0))
                totals[day] = (p_act + act, p_awy + awy, p_blk + blk)
        return totals

    def get_today_study_seconds(self, today: datetime | None = None) -> float:
        """Return total active study seconds recorded on the given local date."""
        ref = (today or datetime.now()).date().isoformat()
        return self._aggregate_by_day().get(ref, (0.0, 0.0, 0.0))[0]

    def get_daily_stats(self, days: int = 7, today: datetime | None = None) -> list[DailyStudyStat]:
        """Return daily study totals for the last N days (oldest to newest)."""
        ref = (today or datetime.now()).date()
        start_date = ref - timedelta(days=days - 1)
        by_day = self._aggregate_by_day()

        stats: list[DailyStudyStat] = []
        for offset in range(days):
            d = (start_date + timedelta(days=offset)).isoformat()
            act, awy, blk = by_day.get(d, (0.0, 0.0, 0.0))
            stats.append(
                DailyStudyStat(
                    date_str=d,
                    active_seconds=act,
                    away_seconds=awy,
                    blocked_seconds=blk,
                )
            )
        return stats

    def get_streak_days(
        self,
        daily_goal_seconds: float = 0.0,
        today: datetime | None = None,
    ) -> int:
        """Count consecutive days meeting the streak minimum, with 1 freeze earned per 7-day run."""
        threshold = max(60.0, daily_goal_seconds) if daily_goal_seconds > 0 else 60.0
        by_day = self._aggregate_by_day()
        totals = {day: vals[0] for day, vals in by_day.items()}
        if not totals:
            return 0

        earliest = min(datetime.fromisoformat(d).date() for d in totals)
        ref_date = (today or datetime.now()).date()

        # Walk forward chronologically so earned freezes (1 per 7 consecutive study days) are exact
        streak = 0
        freezes = 0
        days_since_freeze_grant = 0
        cursor = earliest
        while cursor <= ref_date:
            met = totals.get(cursor.isoformat(), 0.0) >= threshold
            if met:
                streak += 1
                days_since_freeze_grant += 1
                if days_since_freeze_grant >= 7:
                    freezes += 1
                    days_since_freeze_grant = 0
            elif cursor == ref_date:
                # Today is still in progress; preserve yesterday's streak
                break
            elif freezes > 0 and streak > 0:
                freezes -= 1
            else:
                streak = 0
                freezes = 0
                days_since_freeze_grant = 0
            cursor += timedelta(days=1)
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
