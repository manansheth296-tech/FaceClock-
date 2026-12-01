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


@dataclass
class AppConfig:
    """User-configurable settings for FaceClock."""

    # AI presence & attention settings
    detection_mode: str = "landmarker"  # "landmarker", "presence_only", or "yunet"
    camera_index: int = 0
    poll_interval_seconds: float = 0.5
    away_grace_seconds: float = 8.0
    return_confirm_seconds: float = 2.0

    # Head-pose thresholds (degrees) used in "landmarker" attention mode
    max_yaw_degrees: float = 35.0
    max_pitch_up_degrees: float = 25.0
    min_pitch_down_degrees: float = -35.0

    # App & website distraction blocking
    blocked_processes: list[str] = field(default_factory=lambda: list(DEFAULT_BLOCKED_PROCESSES))
    blocked_window_keywords: list[str] = field(
        default_factory=lambda: list(DEFAULT_BLOCKED_WINDOW_KEYWORDS)
    )
    check_all_visible_windows: bool = False
    app_poll_interval_seconds: float = 2.0

    # UI preferences
    always_on_top_mini: bool = True
    show_camera_preview: bool = False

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
