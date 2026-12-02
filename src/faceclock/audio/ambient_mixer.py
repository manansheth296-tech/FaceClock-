"""Multi-track Ambie-style soundscape mixer + wake-up alarm player."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtMultimedia import QSoundEffect

from faceclock.audio.sound_generator import ensure_all_sounds


@dataclass(frozen=True)
class SoundscapeTrack:
    track_id: str
    title: str
    subtitle: str
    accent: str
    filename: str


SOUNDSCAPES: tuple[SoundscapeTrack, ...] = (
    SoundscapeTrack("white_noise", "White Noise", "Velvety focus mask", "#38BDF8", "white_noise.wav"),
    SoundscapeTrack("ocean_pier", "Ocean & Pier", "Rolling waves & pier lap", "#2DD4BF", "ocean_pier.wav"),
    SoundscapeTrack("fireplace", "Fireplace", "Warm hearth & crackles", "#F59E0B", "fireplace.wav"),
    SoundscapeTrack("library", "Book Library", "Quiet room & page turns", "#A78BFA", "library.wav"),
    SoundscapeTrack("coffee_shop", "Coffee Shop", "Soft café murmur & clinks", "#FB7185", "coffee_shop.wav"),
    SoundscapeTrack("rain", "Gentle Rain", "Steady roof rainfall", "#60A5FA", "rain.wav"),
)


class AmbientMixer(QObject):
    """Plays multiple ambient soundscape loops simultaneously with per-track volume & timer."""

    state_changed = Signal()
    timer_updated = Signal(int, int)  # (elapsed_seconds, remaining_countdown_seconds)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._sounds_dir = ensure_all_sounds()
        self._master_volume = 0.75
        self._effects: dict[str, QSoundEffect] = {}
        self._volumes: dict[str, float] = {}
        self._playing: set[str] = set()

        for track in SOUNDSCAPES:
            eff = QSoundEffect(self)
            eff.setSource(QUrl.fromLocalFile(str(self._sounds_dir / track.filename)))
            eff.setLoopCount(int(QSoundEffect.Loop.Infinite.value))
            vol = 0.65
            self._volumes[track.track_id] = vol
            eff.setVolume(vol * self._master_volume)
            self._effects[track.track_id] = eff

        self._wakeup_effect = QSoundEffect(self)
        self._wakeup_effect.setSource(QUrl.fromLocalFile(str(self._sounds_dir / "wakeup_alarm.wav")))
        self._wakeup_effect.setLoopCount(1)
        self._wakeup_effect.setVolume(0.95)

        self._elapsed_seconds = 0
        self._countdown_seconds = 0
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._on_timer_tick)
        self._timer.start()

    @property
    def master_volume(self) -> float:
        return self._master_volume

    def is_playing(self, track_id: str) -> bool:
        return track_id in self._playing

    def active_count(self) -> int:
        return len(self._playing)

    def get_track_volume(self, track_id: str) -> float:
        return self._volumes.get(track_id, 0.65)

    def toggle_track(self, track_id: str) -> bool:
        eff = self._effects.get(track_id)
        if eff is None:
            return False
        if track_id in self._playing:
            eff.stop()
            self._playing.discard(track_id)
            playing = False
        else:
            eff.setVolume(self._volumes[track_id] * self._master_volume)
            eff.play()
            self._playing.add(track_id)
            playing = True
        self.state_changed.emit()
        return playing

    def set_track_volume(self, track_id: str, volume: float) -> None:
        v = max(0.0, min(1.0, volume))
        self._volumes[track_id] = v
        eff = self._effects.get(track_id)
        if eff is not None:
            eff.setVolume(v * self._master_volume)

    def set_master_volume(self, volume: float) -> None:
        self._master_volume = max(0.0, min(1.0, volume))
        for tid, eff in self._effects.items():
            eff.setVolume(self._volumes[tid] * self._master_volume)

    def set_sleep_timer(self, minutes: int) -> None:
        self._countdown_seconds = max(0, minutes * 60)
        self.timer_updated.emit(self._elapsed_seconds, self._countdown_seconds)

    def stop_all(self) -> None:
        for tid in list(self._playing):
            self._effects[tid].stop()
        self._playing.clear()
        self._countdown_seconds = 0
        self.state_changed.emit()
        self.timer_updated.emit(self._elapsed_seconds, self._countdown_seconds)

    def trigger_wakeup_alarm(self) -> None:
        self._wakeup_effect.play()

    def _on_timer_tick(self) -> None:
        if self._playing:
            self._elapsed_seconds += 1
            if self._countdown_seconds > 0:
                self._countdown_seconds -= 1
                if self._countdown_seconds == 0:
                    self.stop_all()
                    return
        self.timer_updated.emit(self._elapsed_seconds, self._countdown_seconds)
