"""Pure, deterministic study-timer state machine with hysteresis and time accounting."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class StudyState(str, Enum):
    """Possible states of a FaceClock study session."""

    IDLE = "idle"
    STUDYING = "studying"
    PAUSED_AWAY = "paused_away"
    PAUSED_BLOCKED_APP = "paused_blocked_app"
    PAUSED_MANUAL = "paused_manual"


@dataclass
class SessionCounters:
    """Accumulated seconds per state during a session."""

    active_study_seconds: float = 0.0
    paused_away_seconds: float = 0.0
    paused_blocked_seconds: float = 0.0
    paused_manual_seconds: float = 0.0

    @property
    def total_elapsed_seconds(self) -> float:
        return (
            self.active_study_seconds
            + self.paused_away_seconds
            + self.paused_blocked_seconds
            + self.paused_manual_seconds
        )


class StudyStateMachine:
    """Drives state transitions from presence/attention and blocked-app signals."""

    def __init__(
        self,
        away_grace_seconds: float = 8.0,
        return_confirm_seconds: float = 2.0,
    ) -> None:
        self.away_grace_seconds = max(0.0, away_grace_seconds)
        self.return_confirm_seconds = max(0.0, return_confirm_seconds)

        self.state: StudyState = StudyState.IDLE
        self.counters = SessionCounters()
        self.blocked_reason: str | None = None

        self._last_tick: float | None = None
        self._away_since: float | None = None
        self._return_since: float | None = None

    def update_thresholds(self, away_grace_seconds: float, return_confirm_seconds: float) -> None:
        """Update debounce thresholds dynamically."""
        self.away_grace_seconds = max(0.0, away_grace_seconds)
        self.return_confirm_seconds = max(0.0, return_confirm_seconds)

    def start(
        self,
        now: float,
        *,
        initial_studying: bool = True,
        initial_blocked_reason: str | None = None,
    ) -> None:
        """Start a fresh study session."""
        self.counters = SessionCounters()
        self._away_since = None
        self._return_since = None
        self._last_tick = now
        if initial_blocked_reason:
            self.blocked_reason = initial_blocked_reason
            self.state = StudyState.PAUSED_BLOCKED_APP
        elif initial_studying:
            self.blocked_reason = None
            self.state = StudyState.STUDYING
        else:
            self.blocked_reason = None
            self.state = StudyState.PAUSED_AWAY

    def pause_manual(self, now: float) -> None:
        """Manually pause the active session; auto-resume will not override this."""
        if self.state == StudyState.IDLE:
            return
        self._accumulate(now)
        self._away_since = None
        self._return_since = None
        self.blocked_reason = None
        self.state = StudyState.PAUSED_MANUAL

    def resume_manual(self, now: float) -> None:
        """Resume from a manual pause."""
        if self.state != StudyState.PAUSED_MANUAL:
            return
        self._accumulate(now)
        self._away_since = None
        self._return_since = None
        self.state = StudyState.STUDYING

    def reclaim_pause_seconds(
        self,
        now: float,
        seconds: float,
        *,
        from_blocked: bool = False,
    ) -> float:
        """Move up to `seconds` from away/blocked pause back into active study without double-counting."""
        if self.state == StudyState.IDLE or seconds <= 0.0:
            return 0.0
        self._accumulate(now)
        if from_blocked:
            reclaim = min(float(seconds), self.counters.paused_blocked_seconds)
            self.counters.paused_blocked_seconds -= reclaim
        else:
            reclaim = min(float(seconds), self.counters.paused_away_seconds)
            self.counters.paused_away_seconds -= reclaim
        self.counters.active_study_seconds += reclaim
        if self.state in (StudyState.PAUSED_AWAY, StudyState.PAUSED_BLOCKED_APP):
            self._away_since = None
            self._return_since = None
            self.blocked_reason = None
            self.state = StudyState.STUDYING
        return reclaim

    def stop(self, now: float) -> SessionCounters:
        """Stop the session and return final accumulated counters."""
        if self.state != StudyState.IDLE:
            self._accumulate(now)
        self.state = StudyState.IDLE
        self.blocked_reason = None
        self._away_since = None
        self._return_since = None
        self._last_tick = None
        return self.counters

    def tick(self, now: float, is_studying: bool, blocked_reason: str | None = None) -> StudyState:
        """Advance time and evaluate state transitions."""
        if self.state == StudyState.IDLE:
            return self.state

        self._accumulate(now)

        if self.state == StudyState.PAUSED_MANUAL:
            return self.state

        # Distraction / blocked app always takes precedence over studying/away.
        if blocked_reason:
            self.blocked_reason = blocked_reason
            self._away_since = None
            self._return_since = None
            self.state = StudyState.PAUSED_BLOCKED_APP
            return self.state

        # Blocked app was closed -> return to studying or away depending on presence.
        if self.state == StudyState.PAUSED_BLOCKED_APP:
            self.blocked_reason = None
            self._away_since = None
            self._return_since = None
            self.state = StudyState.STUDYING if is_studying else StudyState.PAUSED_AWAY
            return self.state

        if self.state == StudyState.STUDYING:
            if is_studying:
                self._away_since = None
            else:
                if self._away_since is None:
                    self._away_since = now
                if now - self._away_since >= self.away_grace_seconds:
                    self.state = StudyState.PAUSED_AWAY
                    self._away_since = None
            return self.state

        if self.state == StudyState.PAUSED_AWAY:
            if not is_studying:
                self._return_since = None
            else:
                if self._return_since is None:
                    self._return_since = now
                if now - self._return_since >= self.return_confirm_seconds:
                    self.state = StudyState.STUDYING
                    self._return_since = None
            return self.state

        return self.state

    def _accumulate(self, now: float) -> None:
        if self._last_tick is None:
            self._last_tick = now
            return

        dt = max(0.0, now - self._last_tick)
        self._last_tick = now

        if self.state == StudyState.STUDYING:
            self.counters.active_study_seconds += dt
        elif self.state == StudyState.PAUSED_AWAY:
            self.counters.paused_away_seconds += dt
        elif self.state == StudyState.PAUSED_BLOCKED_APP:
            self.counters.paused_blocked_seconds += dt
        elif self.state == StudyState.PAUSED_MANUAL:
            self.counters.paused_manual_seconds += dt
