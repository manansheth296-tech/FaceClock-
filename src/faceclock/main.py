"""Application entry point for FaceClock."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from faceclock.core.controller import StudyController
from faceclock.ui.main_window import MainWindow


def get_data_dir() -> Path:
    """Return a writable data directory (AppData when packaged, CWD in dev)."""
    if getattr(sys, "frozen", False):
        base = Path(os.environ.get("LOCALAPPDATA", Path.home()))
        data_dir = base / "FaceClock"
        data_dir.mkdir(parents=True, exist_ok=True)
        return data_dir
    return Path.cwd()


def main() -> int:
    """Launch the FaceClock desktop application."""
    app = QApplication(sys.argv)
    app.setApplicationName("FaceClock")

    data_dir = get_data_dir()
    controller = StudyController(
        config_path=data_dir / "faceclock_config.json",
        db_path=data_dir / "faceclock_sessions.db",
    )
    window = MainWindow(controller)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
