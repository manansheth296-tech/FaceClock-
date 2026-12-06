"""Guided multi-posture calibration wizard for yaw, pitch, and reading EAR baseline."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from faceclock.config import AppConfig
from faceclock.ui.glass_theme import get_theme

SampleTriple = tuple[float, float, float | None]


def compute_calibrated_thresholds(
    main_samples: list[SampleTriple],
    monitor2_samples: list[SampleTriple],
    notebook_samples: list[SampleTriple],
    base_config: AppConfig,
) -> tuple[float, float, float]:
    """Compute (max_yaw_degrees, min_pitch_down_degrees, min_eye_aspect_ratio) from samples."""
    yaw_pool = [abs(y) for y, _, _ in (*main_samples, *monitor2_samples)]
    max_yaw = max(35.0, (max(yaw_pool) + 10.0) if yaw_pool else base_config.max_yaw_degrees)
    max_yaw = min(65.0, round(max_yaw, 1))

    pitch_pool = [p for _, p, _ in (*main_samples, *notebook_samples)]
    min_pitch = min(-35.0, (min(pitch_pool) - 8.0) if pitch_pool else base_config.min_pitch_down_degrees)
    min_pitch = max(-60.0, round(min_pitch, 1))

    nb_ears = [e for _, _, e in notebook_samples if isinstance(e, (int, float)) and e > 0.04]
    if nb_ears:
        avg_ear = sum(nb_ears) / len(nb_ears)
        min_ear = max(0.08, min(0.16, round(avg_ear * 0.72, 3)))
    else:
        min_ear = base_config.min_eye_aspect_ratio

    return max_yaw, min_pitch, min_ear


class CalibrationDialog(QDialog):
    """3-step desk posture calibration (Main Screen, 2nd Monitor, Reading Notebook)."""

    calibration_applied = Signal(float, float, float)

    STEPS = (
        (
            "Step 1 of 3 · Main Screen Posture",
            "Look naturally at your main study screen for 3 seconds so FaceClock learns your neutral center.",
        ),
        (
            "Step 2 of 3 · 2nd Monitor / Side Glance",
            "Look toward your 2nd monitor or side reference material for 3 seconds (or Skip if single-screen).",
        ),
        (
            "Step 3 of 3 · Reading Down at Notebook",
            "Look down at your desk notebook or textbook for 3 seconds to calibrate your reading eyelid baseline.",
        ),
    )

    def __init__(self, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._theme = get_theme(config.theme)
        self._step_idx = 0
        self._samples: list[list[SampleTriple]] = [[], [], []]
        self._latest_sample: SampleTriple | None = None
        self._capturing = False
        self._ticks_left = 0

        self.setWindowTitle("Guided Desk Posture Calibration")
        self.resize(470, 320)
        t = self._theme
        self.setStyleSheet(
            f"""
            QDialog {{ background-color: {t.win_bg}; color: {t.text_primary}; font-family: 'Bahnschrift', 'Segoe UI', sans-serif; }}
            QFrame#calibCard {{ background-color: {t.card_top}; border: 1px solid {t.card_border}; border-radius: 4px; }}
            QPushButton {{
                background-color: {t.btn_bg}; color: {t.text_primary};
                border: 1px solid {t.card_border}; border-radius: 3px;
                padding: 7px 14px; font-weight: 600;
            }}
            QPushButton:hover {{ background-color: {t.btn_hover}; }}
            QPushButton#primaryBtn {{
                background-color: {t.accent_dark}; color: {t.accent_btn_text}; border: none; font-weight: 700;
            }}
            QProgressBar {{
                background-color: {t.well_bg}; border: none; border-radius: 2px; height: 8px; text-align: center;
            }}
            QProgressBar::chunk {{ background-color: {t.accent_dark}; border-radius: 1px; }}
            """
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        card = QFrame()
        card.setObjectName("calibCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)

        self.step_title = QLabel()
        self.step_title.setStyleSheet(f"font-size: 16px; font-weight: 800; color: {t.text_primary};")
        self.step_desc = QLabel()
        self.step_desc.setWordWrap(True)
        self.step_desc.setStyleSheet(f"font-size: 12px; color: {t.text_secondary};")

        self.live_lbl = QLabel("Waiting for face telemetry...")
        self.live_lbl.setStyleSheet(
            f"background-color: {t.well_bg}; border-radius: 8px; padding: 8px 10px;"
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; color: {t.accent_light};"
        )

        self.progress = QProgressBar()
        self.progress.setRange(0, 12)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)

        self.summary_lbl = QLabel("")
        self.summary_lbl.setWordWrap(True)
        self.summary_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {t.accent_light};")

        lay.addWidget(self.step_title)
        lay.addWidget(self.step_desc)
        lay.addWidget(self.live_lbl)
        lay.addWidget(self.progress)
        lay.addWidget(self.summary_lbl)
        root.addWidget(card, stretch=1)

        btn_row = QHBoxLayout()
        self.skip_btn = QPushButton("Skip Step")
        self.skip_btn.clicked.connect(self._advance_step)
        self.capture_btn = QPushButton("Capture 3s Sample")
        self.capture_btn.setObjectName("primaryBtn")
        self.capture_btn.clicked.connect(self._start_capture)
        self.apply_btn = QPushButton("Apply Calibration")
        self.apply_btn.setObjectName("primaryBtn")
        self.apply_btn.setVisible(False)
        self.apply_btn.clicked.connect(self._apply_and_close)
        btn_row.addWidget(self.skip_btn)
        btn_row.addStretch()
        btn_row.addWidget(self.capture_btn)
        btn_row.addWidget(self.apply_btn)
        root.addLayout(btn_row)

        self._timer = QTimer(self)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._on_sample_tick)
        self._render_step()

    def on_live_telemetry(self, yaw: object, pitch: object, ear: object) -> None:
        if isinstance(yaw, (int, float)) and isinstance(pitch, (int, float)):
            ear_val = float(ear) if isinstance(ear, (int, float)) else None
            self._latest_sample = (float(yaw), float(pitch), ear_val)
            ear_txt = f"{ear_val:.2f}" if ear_val is not None else "--"
            self.live_lbl.setText(f"Live: Yaw {yaw:+.1f}°  |  Pitch {pitch:+.1f}°  |  Eye {ear_txt}")
        else:
            self._latest_sample = None
            self.live_lbl.setText("Live: No face detected — face the camera")

    def _render_step(self) -> None:
        if self._step_idx < len(self.STEPS):
            title, desc = self.STEPS[self._step_idx]
            self.step_title.setText(title)
            self.step_desc.setText(desc)
            self.progress.setValue(0)
            self.capture_btn.setVisible(True)
            self.capture_btn.setEnabled(True)
            self.skip_btn.setVisible(True)
            self.apply_btn.setVisible(False)
        else:
            max_yaw, min_pitch, min_ear = compute_calibrated_thresholds(
                self._samples[0], self._samples[1], self._samples[2], self._config
            )
            self.step_title.setText("Calibration Ready")
            self.step_desc.setText("Review your personalized attention thresholds before applying:")
            self.summary_lbl.setText(
                f"Max Yaw: ±{max_yaw:.1f}°   |   Down Pitch: {min_pitch:.1f}°   |   Reading Eye EAR: {min_ear:.3f}"
            )
            self.progress.setValue(12)
            self.capture_btn.setVisible(False)
            self.skip_btn.setVisible(False)
            self.apply_btn.setVisible(True)

    def _start_capture(self) -> None:
        self._capturing = True
        self._ticks_left = 12
        self._samples[self._step_idx].clear()
        self.capture_btn.setEnabled(False)
        self.progress.setValue(0)
        self._timer.start()

    def _on_sample_tick(self) -> None:
        if self._latest_sample is not None:
            self._samples[self._step_idx].append(self._latest_sample)
        self._ticks_left -= 1
        self.progress.setValue(12 - max(0, self._ticks_left))
        if self._ticks_left <= 0:
            self._timer.stop()
            self._capturing = False
            self._advance_step()

    def _advance_step(self) -> None:
        self._timer.stop()
        self._capturing = False
        self._step_idx += 1
        self._render_step()

    def _apply_and_close(self) -> None:
        max_yaw, min_pitch, min_ear = compute_calibrated_thresholds(
            self._samples[0], self._samples[1], self._samples[2], self._config
        )
        self.calibration_applied.emit(max_yaw, min_pitch, min_ear)
        self.accept()


def apply_calibration_to_config(
    config: AppConfig, max_yaw: float, min_pitch: float, min_ear: float
) -> AppConfig:
    """Return a copy of config updated with calibrated posture thresholds."""
    return replace(
        config,
        max_yaw_degrees=max_yaw,
        min_pitch_down_degrees=min_pitch,
        min_eye_aspect_ratio=min_ear,
    )
