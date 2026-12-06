"""Windows process and active-window distraction detector."""

from __future__ import annotations

import ctypes
import re
from collections.abc import Iterable

import psutil


def get_running_process_names() -> set[str]:
    """Return lowercased names of currently running processes."""
    names: set[str] = set()
    for proc in psutil.process_iter(["name"]):
        try:
            name = proc.info.get("name")
            if name:
                names.add(name.lower())
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return names


def _get_window_title(hwnd: int) -> str:
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value.strip()


def get_foreground_window_title() -> str:
    """Return the title of the currently focused Windows window."""
    try:
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        hwnd = user32.GetForegroundWindow()
        return _get_window_title(hwnd) if hwnd else ""
    except Exception:
        return ""


def get_visible_window_titles() -> list[str]:
    """Return titles of all visible top-level Windows windows."""
    titles: list[str] = []
    try:
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        def callback(hwnd: int, _lparam: int) -> bool:
            if user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd):
                title = _get_window_title(hwnd)
                if title and "faceclock" not in title.lower():
                    titles.append(title)
            return True

        user32.EnumWindows(enum_proc(callback), 0)
    except Exception:
        return []
    return titles


def _is_window_allowed(lowered_title: str, allowed_patterns: list[re.Pattern[str]]) -> bool:
    return any(pat.search(lowered_title) for pat in allowed_patterns)


def find_blocked_reason(
    blocked_processes: Iterable[str],
    blocked_window_keywords: Iterable[str],
    check_all_visible_windows: bool = False,
    allowed_window_keywords: Iterable[str] = (),
    session_allowed_titles: Iterable[str] = (),
    *,
    process_names: set[str] | None = None,
    foreground_title: str | None = None,
    visible_titles: list[str] | None = None,
) -> str | None:
    """Return a human-readable block reason if a blocked app or window is detected."""
    proc_set = process_names if process_names is not None else get_running_process_names()
    proc_stems = {p[:-4] if p.endswith(".exe") else p for p in proc_set}
    for proc in blocked_processes:
        normalized = proc.strip().lower()
        stem = normalized[:-4] if normalized.endswith(".exe") else normalized
        if normalized and (normalized in proc_set or stem in proc_stems):
            return f"App: {proc.strip()}"

    keywords = [kw.strip().lower() for kw in blocked_window_keywords if kw.strip()]
    if not keywords:
        return None

    allowed_patterns = [
        re.compile(rf"\b{re.escape(akw.strip().lower())}\b")
        for akw in allowed_window_keywords
        if akw.strip()
    ]
    session_allowed = {t.strip().lower() for t in session_allowed_titles if t.strip()}

    if check_all_visible_windows:
        titles = visible_titles if visible_titles is not None else get_visible_window_titles()
    else:
        fg = foreground_title if foreground_title is not None else get_foreground_window_title()
        titles = [fg] if fg else []

    for title in titles:
        lowered = title.lower()
        if lowered in session_allowed:
            continue
        if allowed_patterns and _is_window_allowed(lowered, allowed_patterns):
            continue
        for kw in keywords:
            if kw in lowered:
                short_title = title if len(title) <= 42 else f"{title[:39]}..."
                return f"Window: {short_title}"

    return None
