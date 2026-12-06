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


def test_allowed_window_keywords_whole_word_matching() -> None:
    from faceclock.config import DEFAULT_ALLOWED_WINDOW_KEYWORDS, FOCUS_PROFILES

    assert "mit" not in DEFAULT_ALLOWED_WINDOW_KEYWORDS
    assert "study" not in DEFAULT_ALLOWED_WINDOW_KEYWORDS
    assert "youtube" not in FOCUS_PROFILES["Lecture"]["blocked_window_keywords"]

    allowed_reason = find_blocked_reason(
        blocked_processes=[],
        blocked_window_keywords=["youtube"],
        allowed_window_keywords=DEFAULT_ALLOWED_WINDOW_KEYWORDS,
        process_names={"chrome.exe"},
        foreground_title="CS50 Lecture 1 - YouTube - Google Chrome",
    )
    assert allowed_reason is None

    # Whole-word matching: "limit" or "mitigate" must not match if someone adds "mit",
    # and default allowlist must not allow unrelated YouTube videos.
    blocked_reason = find_blocked_reason(
        blocked_processes=[],
        blocked_window_keywords=["youtube"],
        allowed_window_keywords=DEFAULT_ALLOWED_WINDOW_KEYWORDS,
        process_names={"chrome.exe"},
        foreground_title="Limitless Gaming Highlights - YouTube - Google Chrome",
    )
    assert blocked_reason is not None
    assert "YouTube" in blocked_reason


def test_session_allowed_titles_unblocks_only_that_window() -> None:
    allowed_title = "Funny Cats - YouTube - Google Chrome"
    assert (
        find_blocked_reason(
            blocked_processes=[],
            blocked_window_keywords=["youtube", "twitch"],
            session_allowed_titles=[allowed_title],
            process_names={"chrome.exe"},
            foreground_title=allowed_title,
        )
        is None
    )
    assert (
        find_blocked_reason(
            blocked_processes=[],
            blocked_window_keywords=["youtube", "twitch"],
            session_allowed_titles=[allowed_title],
            process_names={"chrome.exe"},
            foreground_title="Gaming Stream - Twitch",
        )
        == "Window: Gaming Stream - Twitch"
    )
