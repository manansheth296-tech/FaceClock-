"""Ambie-inspired multi-track ambient soundscape mixer view for FaceClock Studio."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from faceclock.audio.ambient_mixer import SOUNDSCAPES, AmbientMixer, SoundscapeTrack
from faceclock.core.controller import format_duration
from faceclock.ui.glass_theme import get_theme


class SoundTile(QFrame):
    """Individual ambient sound tile with play toggle and volume slider."""

    def __init__(
        self,
        track: SoundscapeTrack,
        mixer: AmbientMixer,
        theme_name: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.track = track
        self.mixer = mixer
        self._theme = get_theme(theme_name)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.dot = QLabel("●")
        self.dot.setFixedWidth(14)
        self.title_lbl = QLabel(track.title)
        self.toggle_btn = QPushButton("Play")
        self.toggle_btn.setFixedHeight(28)
        self.toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_btn.clicked.connect(self._on_toggle)
        top.addWidget(self.dot)
        top.addWidget(self.title_lbl)
        top.addStretch()
        top.addWidget(self.toggle_btn)
        lay.addLayout(top)

        self.sub_lbl = QLabel(track.subtitle)
        lay.addWidget(self.sub_lbl)

        vol_row = QHBoxLayout()
        vol_row.setSpacing(8)
        self.vol_lbl = QLabel("65%")
        self.vol_lbl.setFixedWidth(34)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setValue(int(mixer.get_track_volume(track.track_id) * 100))
        self.slider.valueChanged.connect(self._on_volume)
        vol_row.addWidget(self.slider, stretch=1)
        vol_row.addWidget(self.vol_lbl)
        lay.addLayout(vol_row)

        self.refresh_state()

    def _on_toggle(self) -> None:
        self.mixer.toggle_track(self.track.track_id)

    def _on_volume(self, val: int) -> None:
        self.vol_lbl.setText(f"{val}%")
        self.mixer.set_track_volume(self.track.track_id, val / 100.0)

    def apply_theme(self, theme_name: str) -> None:
        self._theme = get_theme(theme_name)
        self.refresh_state()

    def refresh_state(self) -> None:
        t = self._theme
        playing = self.mixer.is_playing(self.track.track_id)
        border = self.track.accent if playing else t.card_border
        bg = t.card_top if playing else t.well_bg
        self.setStyleSheet(
            f"SoundTile {{ background-color: {bg}; border: 1px solid {border}; border-radius: 16px; }}"
        )
        self.dot.setStyleSheet(
            f"font-size: 12px; color: {self.track.accent if playing else t.text_secondary}; background: transparent;"
        )
        self.title_lbl.setStyleSheet(
            f"font-size: 14px; font-weight: 700; color: {t.text_primary}; background: transparent;"
        )
        self.sub_lbl.setStyleSheet(
            f"font-size: 11px; color: {t.text_secondary}; background: transparent;"
        )
        self.vol_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 600; color: {t.text_secondary}; background: transparent;"
        )
        self.toggle_btn.setText("Playing" if playing else "Play")
        if playing:
            self.toggle_btn.setStyleSheet(
                f"background-color: {self.track.accent}; color: #0B111B; border: none; border-radius: 8px; padding: 4px 12px; font-weight: 700; font-size: 11px;"
            )
        else:
            self.toggle_btn.setStyleSheet(
                f"background-color: {t.btn_bg}; color: {t.text_primary}; border: 1px solid {t.btn_border}; border-radius: 8px; padding: 4px 12px; font-weight: 600; font-size: 11px;"
            )


class AmbientView(QWidget):
    """Ambie-style multi-track white noise & soundscape mixer page."""

    def __init__(self, mixer: AmbientMixer, theme_name: str = "Midnight Glass", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.mixer = mixer
        self._theme = get_theme(theme_name)
        self._tiles: list[SoundTile] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        # Header + Mix Timer + Master Volume
        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        self.title_lbl = QLabel("Ambient Mixer")
        self.title_lbl.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {self._theme.text_primary};")

        self.timer_pill = QLabel("Listening 00:00:00")
        self.timer_pill.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 700; color: {self._theme.accent_light};"
            f"background-color: {self._theme.accent_tint_bg}; border: 1px solid {self._theme.accent_tint_border};"
            "border-radius: 9px; padding: 5px 10px;"
        )

        self.sleep_combo = QComboBox()
        for label, mins in (("Timer: Off", 0), ("Sleep: 15m", 15), ("Sleep: 30m", 30), ("Sleep: 45m", 45), ("Sleep: 60m", 60)):
            self.sleep_combo.addItem(label, mins)
        self.sleep_combo.currentIndexChanged.connect(
            lambda: self.mixer.set_sleep_timer(int(self.sleep_combo.currentData() or 0))
        )

        self.master_lbl = QLabel("Master 75%")
        self.master_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {self._theme.text_secondary};")
        self.master_slider = QSlider(Qt.Orientation.Horizontal)
        self.master_slider.setFixedWidth(110)
        self.master_slider.setRange(0, 100)
        self.master_slider.setValue(int(mixer.master_volume * 100))
        self.master_slider.valueChanged.connect(self._on_master_vol)

        self.stop_all_btn = QPushButton("Stop All")
        self.stop_all_btn.clicked.connect(self.mixer.stop_all)

        hdr.addWidget(self.title_lbl)
        hdr.addSpacing(6)
        hdr.addWidget(self.timer_pill)
        hdr.addStretch()
        hdr.addWidget(self.sleep_combo)
        hdr.addWidget(self.master_lbl)
        hdr.addWidget(self.master_slider)
        hdr.addWidget(self.stop_all_btn)
        root.addLayout(hdr)

        # Subtitle
        self.sub_lbl = QLabel("Layer multiple sounds together — each tile mixes independently with your study session.")
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {self._theme.text_secondary};")
        root.addWidget(self.sub_lbl)

        # 3x2 Sound Tiles Grid inside a stageSurface
        stage = QFrame()
        stage.setObjectName("stageSurface")
        grid = QGridLayout(stage)
        grid.setContentsMargins(16, 16, 16, 16)
        grid.setSpacing(12)

        for idx, track in enumerate(SOUNDSCAPES):
            tile = SoundTile(track, mixer, theme_name, self)
            self._tiles.append(tile)
            grid.addWidget(tile, idx // 3, idx % 3)

        root.addWidget(stage, stretch=1)

        mixer.state_changed.connect(self._refresh_tiles)
        mixer.timer_updated.connect(self._on_timer_updated)

    def _on_master_vol(self, val: int) -> None:
        self.master_lbl.setText(f"Master {val}%")
        self.mixer.set_master_volume(val / 100.0)

    def _refresh_tiles(self) -> None:
        for tile in self._tiles:
            tile.refresh_state()

    def _on_timer_updated(self, elapsed_s: int, remaining_s: int) -> None:
        if remaining_s > 0:
            self.timer_pill.setText(f"Sleep in {format_duration(remaining_s)}")
        else:
            self.timer_pill.setText(f"Listening {format_duration(elapsed_s)}")

    def apply_theme(self, theme_name: str) -> None:
        self._theme = get_theme(theme_name)
        t = self._theme
        self.title_lbl.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {t.text_primary};")
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {t.text_secondary};")
        self.master_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {t.text_secondary};")
        self.timer_pill.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 700; color: {t.accent_light};"
            f"background-color: {t.accent_tint_bg}; border: 1px solid {t.accent_tint_border};"
            "border-radius: 9px; padding: 5px 10px;"
        )
        for tile in self._tiles:
            tile.apply_theme(theme_name)
