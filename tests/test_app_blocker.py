"""Unit tests for process and window-title distraction detection."""

from faceclock.detectors.app_blocker import find_blocked_reason


def test_detects_blocked_process_case_insensitive() -> None:
    reason = find_blocked_reason(
        blocked_processes=["steam.exe", "valorant.exe"],
        blocked_window_keywords=["youtube"],
        process_names={"explorer.exe", "steam.exe", "code.exe"},
        foreground_title="Visual Studio Code",
    )
    assert reason == "App: steam.exe"


def test_detects_blocked_foreground_site_keyword() -> None:
    reason = find_blocked_reason(
        blocked_processes=["steam.exe"],
        blocked_window_keywords=["youtube", "instagram", "discord"],
        process_names={"chrome.exe"},
        foreground_title="My Feed - Instagram - Google Chrome",
    )
    assert reason == "Window: My Feed - Instagram - Google Chrome"


def test_allows_study_windows_when_no_blocked_apps_running() -> None:
    reason = find_blocked_reason(
        blocked_processes=["steam.exe"],
        blocked_window_keywords=["youtube", "instagram", "discord"],
        process_names={"code.exe", "chrome.exe"},
        foreground_title="Linear Algebra Lecture Notes.pdf - Google Chrome",
    )
    assert reason is None


def test_check_all_visible_windows_flag() -> None:
    reason = find_blocked_reason(
        blocked_processes=[],
        blocked_window_keywords=["youtube"],
        check_all_visible_windows=True,
        process_names={"chrome.exe"},
        foreground_title="Notes.md",
        visible_titles=["Notes.md", "Funny Cats - YouTube - Google Chrome"],
    )
    assert reason is not None
    assert "YouTube" in reason
