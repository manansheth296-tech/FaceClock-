"""Multi-track Ambie-style soundscape mixer using QMediaPlayer + QAudioOutput."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QSoundEffect

from faceclock.audio.sound_generator import ensure_all_sounds


@dataclass(frozen=True)
class SoundscapeTrack:
    track_id: str
    title: str
    subtitle: str
    accent: str
    filename: str
    image_name: str


SOUNDSCAPES: tuple[SoundscapeTrack, ...] = (
    SoundscapeTrack("focus_mask", "Deep Focus Mask", "Velvety warm brown noise", "#38BDF8", "focus_mask.wav", "focus_mask.jpg"),
    SoundscapeTrack("ocean_pier", "Ocean & Pier", "Rolling waves & pier lap", "#2DD4BF", "ocean_pier.ogg", "ocean_pier.jpg"),
    SoundscapeTrack("fireplace", "Fireplace", "Warm hearth & wood crackles", "#F59E0B", "fireplace.ogg", "fireplace.jpg"),
    SoundscapeTrack("library", "Book Library", "Quiet study room & distant rain", "#A78BFA", "library.wav", "library.jpg"),
    SoundscapeTrack("coffee_shop", "Coffee Shop", "Warm café murmur & ambience", "#FB7185", "coffee_shop.ogg", "coffee_shop.jpg"),
    SoundscapeTrack("rain", "Gentle Rain", "Natural steady rainfall", "#60A5FA", "rain.ogg", "rain.jpg"),
)


class AmbientMixer(QObject):
    """Plays multiple real field-recording & studio soundscapes simultaneously."""

    state_changed = Signal()
    timer_updated = Signal(int, int)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._sounds_dir = ensure_all_sounds()
        self._master_volume = 0.75
        self._players: dict[str, QMediaPlayer] = {}
        self._outputs: dict[str, QAudioOutput] = {}
        self._volumes: dict[str, float] = {}
        self._playing: set[str] = set()

        for track in SOUNDSCAPES:
            player = QMediaPlayer(self)
            out = QAudioOutput(self)
            player.setAudioOutput(out)
            path = self._sounds_dir / track.filename
            if not path.exists():
                # Fallback to .wav if .ogg is missing
                alt = path.with_suffix(".wav")
                if alt.exists():
                    path = alt
            player.setSource(QUrl.fromLocalFile(str(path)))
            player.setLoops(QMediaPlayer.Loops.Infinite)
            vol = 0.65
            self._volumes[track.track_id] = vol
            out.setVolume(vol * self._master_volume)
            self._players[track.track_id] = player
            self._outputs[track.track_id] = out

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
        player = self._players.get(track_id)
        out = self._outputs.get(track_id)
        if player is None or out is None:
            return False
        if track_id in self._playing:
            player.stop()
            self._playing.discard(track_id)
            playing = False
        else:
            out.setVolume(self._volumes[track_id] * self._master_volume)
            player.play()
            self._playing.add(track_id)
            playing = True
        self.state_changed.emit()
        return playing

    def set_track_volume(self, track_id: str, volume: float) -> None:
        v = max(0.0, min(1.0, volume))
        self._volumes[track_id] = v
        out = self._outputs.get(track_id)
        if out is not None:
            out.setVolume(v * self._master_volume)

    def set_master_volume(self, volume: float) -> None:
        self._master_volume = max(0.0, min(1.0, volume))
        for tid, out in self._outputs.items():
            out.setVolume(self._volumes[tid] * self._master_volume)

    def set_sleep_timer(self, minutes: int) -> None:
        self._countdown_seconds = max(0, minutes * 60)
        self.timer_updated.emit(self._elapsed_seconds, self._countdown_seconds)

    def stop_all(self) -> None:
        for tid in list(self._playing):
            self._players[tid].stop()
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
