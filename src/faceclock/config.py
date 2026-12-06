"""Configuration management for FaceClock."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

DEFAULT_BLOCKED_PROCESSES: list[str] = [
    "steam.exe",
    "epicgameslauncher.exe",
    "riotclientservices.exe",
    "valorant.exe",
    "valorant-win64-shipping.exe",
    "leagueclient.exe",
    "discord.exe",
    "battle.net.exe",
    "eaapp.exe",
    "robloxplayerbeta.exe",
]

DEFAULT_BLOCKED_WINDOW_KEYWORDS: list[str] = [
    "youtube",
    "instagram",
    "discord",
    "twitch",
    "tiktok",
    "reddit",
    "netflix",
    "steam",
]

DEFAULT_ALLOWED_WINDOW_KEYWORDS: list[str] = [
    "lecture",
    "course",
    "tutorial",
    "opencourseware",
    "khan academy",
    "nptel",
]

DEFAULT_SUBJECT_TAGS: list[str] = [
    "General",
    "Coding",
    "Math",
    "Reading",
    "Exam Prep",
]

FOCUS_PROFILES: dict[str, dict[str, list[str]]] = {
    "Deep Study": {
        "blocked_processes": list(DEFAULT_BLOCKED_PROCESSES),
        "blocked_window_keywords": list(DEFAULT_BLOCKED_WINDOW_KEYWORDS),
    },
    "Lecture": {
        "blocked_processes": list(DEFAULT_BLOCKED_PROCESSES),
        "blocked_window_keywords": [
            kw for kw in DEFAULT_BLOCKED_WINDOW_KEYWORDS if kw != "youtube"
        ],
    },
    "Coding": {
        "blocked_processes": [
            p for p in DEFAULT_BLOCKED_PROCESSES if p != "discord.exe"
        ],
        "blocked_window_keywords": [
            kw for kw in DEFAULT_BLOCKED_WINDOW_KEYWORDS if kw not in ("youtube", "discord")
        ],
    },
}


@dataclass
class AppConfig:
    """User-configurable settings for FaceClock."""

    # AI presence & attention settings
    detection_mode: str = "landmarker"  # "landmarker" or "presence_only"
    camera_source_mode: str = "usb"  # "usb", "ip_stream", or "phone_cam"
    ip_camera_url: str = ""
    camera_index: int = 1
    backup_camera_index: int = 0
    enable_dual_camera: bool = False
    secondary_camera_source: str = "phone_cam"  # "usb", "ip_stream", or "phone_cam"
    secondary_camera_index: int = 0
    secondary_ip_camera_url: str = ""
    phone_cam_port: int = 8765
    camera_connect_timeout_seconds: float = 5.0
    poll_interval_seconds: float = 0.1
    preview_fps: int = 28
    ai_inference_fps: float = 6.5
    enable_adaptive_low_power: bool = True
    low_power_fps: float = 1.0
    away_grace_seconds: float = 8.0
    return_confirm_seconds: float = 2.0

    # Hands-free auto-start
    auto_start_when_seated: bool = False
    auto_start_confirm_seconds: float = 3.0

    # Head-pose & eye-closure thresholds used in "landmarker" attention mode
    max_yaw_degrees: float = 35.0
    max_pitch_up_degrees: float = 25.0
    min_pitch_down_degrees: float = -35.0
    min_eye_aspect_ratio: float = 0.14
    enable_eye_wakeup_alarm: bool = True
    eye_closed_alarm_seconds: float = 20.0

    # Dedicated fast YOLO phone detector & Pose desk-presence fallback
    enable_phone_detector: bool = True
    phone_confidence_threshold: float = 0.28
    enable_pose_fallback: bool = True

    # Optional local GPU VLM check (e.g. Ollama moondream on RTX 3050)
    enable_vlm_check: bool = False
    vlm_model: str = "moondream"
    vlm_endpoint: str = "http://localhost:11434/api/generate"
    vlm_interval_seconds: float = 5.0

    # Study Snapshot Audit (privacy-first: off by default, pause-only opt-in)
    enable_study_snapshots: bool = False
    pause_only_snapshots: bool = False
    snapshot_interval_seconds: float = 120.0
    snapshot_retention_days: int = 7

    # Focus goals, Streak, Pomodoro & Subjects
    daily_goal_minutes: int = 120
    streak_minimum_minutes: int = 20
    pomodoro_enabled: bool = False
    pomodoro_work_minutes: int = 50
    pomodoro_break_minutes: int = 10
    subject_tags: list[str] = field(default_factory=lambda: list(DEFAULT_SUBJECT_TAGS))
    active_subject: str = "General"

    # App & website distraction blocking
    active_profile: str = "Deep Study"
    blocked_processes: list[str] = field(default_factory=lambda: list(DEFAULT_BLOCKED_PROCESSES))
    blocked_window_keywords: list[str] = field(
        default_factory=lambda: list(DEFAULT_BLOCKED_WINDOW_KEYWORDS)
    )
    allowed_window_keywords: list[str] = field(
        default_factory=lambda: list(DEFAULT_ALLOWED_WINDOW_KEYWORDS)
    )
    check_all_visible_windows: bool = True
    app_poll_interval_seconds: float = 2.0
    distraction_nudge_seconds: float = 15.0

    # UI & Notification preferences
    theme: str = "Midnight Glass"
    always_on_top_mini: bool = True
    minimize_to_mini_clock: bool = False
    enable_notifications: bool = True
    enable_streak_reminder: bool = True
    show_camera_preview: bool = True

    @classmethod
    def load(cls, path: Path) -> AppConfig:
        """Load configuration from JSON, falling back to defaults for missing keys."""
        if not path.exists():
            cfg = cls()
            cfg.save(path)
            return cfg

        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cls()

        defaults = asdict(cls())
        merged = {**defaults, **{k: v for k, v in raw.items() if k in defaults}}
        return cls(**merged)

    def save(self, path: Path) -> None:
        """Persist configuration to JSON."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
