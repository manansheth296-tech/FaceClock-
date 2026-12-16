"""Unit tests for the study-timer state machine and time accounting."""

from faceclock.core.state_machine import StudyState, StudyStateMachine


def test_away_grace_and_return_confirm() -> None:
    sm = StudyStateMachine(away_grace_seconds=8.0, return_confirm_seconds=2.0)
    sm.start(0.0)
    assert sm.state == StudyState.STUDYING

    # Studying for 10s
    assert sm.tick(10.0, is_studying=True) == StudyState.STUDYING
    assert sm.counters.active_study_seconds == 10.0

    # Briefly away for 5s (< 8s grace) -> stays STUDYING
    assert sm.tick(15.0, is_studying=False) == StudyState.STUDYING
    assert sm.tick(17.9, is_studying=False) == StudyState.STUDYING

    # Crosses 8s grace (15.0 -> 23.0 = 8.0s away) -> transitions to PAUSED_AWAY
    assert sm.tick(23.0, is_studying=False) == StudyState.PAUSED_AWAY
    assert sm.counters.active_study_seconds == 23.0

    # Away for 10 more seconds
    assert sm.tick(33.0, is_studying=False) == StudyState.PAUSED_AWAY
    assert sm.counters.paused_away_seconds == 10.0

    # Comes back at t=35, not yet confirmed until t=37
    assert sm.tick(35.0, is_studying=True) == StudyState.PAUSED_AWAY
    assert sm.tick(36.5, is_studying=True) == StudyState.PAUSED_AWAY
    assert sm.tick(37.0, is_studying=True) == StudyState.STUDYING


def test_blocked_app_takes_precedence_and_resumes_when_closed() -> None:
    sm = StudyStateMachine(away_grace_seconds=5.0, return_confirm_seconds=2.0)
    sm.start(0.0)

    sm.tick(5.0, is_studying=True)
    # Blocked app opened
    assert sm.tick(6.0, is_studying=True, blocked_reason="App: steam.exe") == StudyState.PAUSED_BLOCKED_APP
    assert sm.blocked_reason == "App: steam.exe"

    # Time spent while blocked goes into paused_blocked_seconds
    sm.tick(16.0, is_studying=True, blocked_reason="App: steam.exe")
    assert sm.counters.paused_blocked_seconds == 10.0

    # Blocked app closed while user is present -> resumes STUDYING
    assert sm.tick(17.0, is_studying=True, blocked_reason=None) == StudyState.STUDYING
    assert sm.blocked_reason is None


def test_manual_pause_is_not_overridden_by_presence() -> None:
    sm = StudyStateMachine()
    sm.start(0.0)
    sm.tick(4.0, is_studying=True)
    sm.pause_manual(5.0)
    assert sm.state == StudyState.PAUSED_MANUAL

    # Even if user is studying and no blocked apps, stays PAUSED_MANUAL
    assert sm.tick(15.0, is_studying=True, blocked_reason=None) == StudyState.PAUSED_MANUAL
    assert sm.counters.paused_manual_seconds == 10.0

    sm.resume_manual(15.0)
    assert sm.state == StudyState.STUDYING
    counters = sm.stop(20.0)
    assert counters.active_study_seconds == 10.0
    assert sm.state == StudyState.IDLE


def test_reclaim_pause_seconds_no_double_counting() -> None:
    sm = StudyStateMachine(away_grace_seconds=5.0, return_confirm_seconds=2.0)
    sm.start(0.0)
    sm.tick(10.0, is_studying=True)
    sm.tick(15.0, is_studying=False)  # starts 5s grace
    sm.tick(20.0, is_studying=False)  # enters PAUSED_AWAY
    assert sm.state == StudyState.PAUSED_AWAY
    sm.tick(30.0, is_studying=False)  # 10s paused away
    total_before = sm.counters.total_elapsed_seconds

    reclaimed = sm.reclaim_pause_seconds(30.0, 10.0, from_blocked=False)
    assert reclaimed == 10.0
    assert sm.state == StudyState.STUDYING
    assert sm.counters.paused_away_seconds == 0.0
    assert sm.counters.active_study_seconds == 30.0
    assert sm.counters.total_elapsed_seconds == total_before


def test_start_inactive_or_blocked_does_not_credit_active_time() -> None:
    sm_away = StudyStateMachine(away_grace_seconds=5.0, return_confirm_seconds=2.0)
    sm_away.start(0.0, initial_studying=False)
    assert sm_away.state == StudyState.PAUSED_AWAY
    sm_away.tick(10.0, is_studying=False)
    assert sm_away.counters.active_study_seconds == 0.0
    assert sm_away.counters.paused_away_seconds == 10.0

    sm_blk = StudyStateMachine(away_grace_seconds=5.0, return_confirm_seconds=2.0)
    sm_blk.start(0.0, initial_studying=False, initial_blocked_reason="App: discord.exe")
    assert sm_blk.state == StudyState.PAUSED_BLOCKED_APP
    sm_blk.tick(15.0, is_studying=True, blocked_reason="App: discord.exe")
    assert sm_blk.counters.active_study_seconds == 0.0
    assert sm_blk.counters.paused_blocked_seconds == 15.0
