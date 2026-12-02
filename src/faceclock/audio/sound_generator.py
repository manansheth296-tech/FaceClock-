"""High-fidelity offline soundscape generator & asset path resolver."""

from __future__ import annotations

import sys
import wave
from pathlib import Path

import numpy as np

SAMPLE_RATE = 44100


def resolve_sounds_dir() -> Path:
    """Locate assets/sounds both in dev mode and inside a PyInstaller bundle."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "assets" / "sounds"
        if bundled.exists():
            return bundled
    repo_relative = Path(__file__).resolve().parents[3] / "assets" / "sounds"
    repo_relative.mkdir(parents=True, exist_ok=True)
    return repo_relative


def resolve_images_dir() -> Path:
    """Locate assets/images both in dev mode and inside a PyInstaller bundle."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "assets" / "images"
        if bundled.exists():
            return bundled
    repo_relative = Path(__file__).resolve().parents[3] / "assets" / "images"
    repo_relative.mkdir(parents=True, exist_ok=True)
    return repo_relative


def _fft_shaped_noise(
    n: int,
    slope: float,
    cutoff_hz: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """Generate seamless stereo noise with exact 1/f^slope spectrum via FFT."""
    freqs = np.fft.rfftfreq(n, d=1.0 / SAMPLE_RATE)
    # 1/f^slope shaping + gentle low-pass rolloff above cutoff_hz
    mag = 1.0 / np.maximum(freqs, 18.0) ** slope
    rolloff = 1.0 / (1.0 + (freqs / cutoff_hz) ** 2)
    shape = mag * rolloff
    shape[0] = 0.0

    channels = []
    for _ in range(2):
        phases = rng.uniform(0.0, 2.0 * np.pi, size=len(freqs))
        spec = shape * np.exp(1j * phases)
        sig = np.fft.irfft(spec, n=n).astype(np.float32)
        sig /= max(1e-5, float(np.max(np.abs(sig))))
        channels.append(sig)
    return np.column_stack(channels)


def _write_wav(path: Path, stereo: np.ndarray) -> None:
    clipped = np.clip(stereo, -0.96, 0.96)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def ensure_all_sounds(sounds_dir: Path | None = None, force_regen_synth: bool = False) -> Path:
    """Ensure high-quality studio brown-noise, library room tone, and wakeup chime exist."""
    out_dir = sounds_dir or resolve_sounds_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(20261202)

    dur_s = 16
    n = SAMPLE_RATE * dur_s
    t = np.linspace(0.0, dur_s, n, endpoint=False, dtype=np.float32)[:, None]

    # 1. Deep Focus Mask (true FFT 1/f^0.95 velvety brown/pink noise, zero harsh hiss)
    p = out_dir / "focus_mask.wav"
    if force_regen_synth or not p.exists():
        brown = _fft_shaped_noise(n, slope=0.92, cutoff_hz=900.0, rng=rng)
        breathe = 0.88 + 0.12 * np.sin(2.0 * np.pi * (1.0 / 8.0) * t)
        _write_wav(p, brown * breathe * 0.62)

    # 2. Book Library (warm quiet room air + muffled distant rain-on-window)
    p = out_dir / "library.wav"
    if force_regen_synth or not p.exists():
        room = _fft_shaped_noise(n, slope=1.05, cutoff_hz=420.0, rng=rng) * 0.45
        distant = _fft_shaped_noise(n, slope=0.65, cutoff_hz=1400.0, rng=rng) * 0.14
        _write_wav(p, (room + distant) * 0.72)

    # 3. Eye-Closed Wake-Up Alarm (crisp ascending 4-note chime)
    p = out_dir / "wakeup_alarm.wav"
    if not p.exists():
        alarm_n = int(SAMPLE_RATE * 1.6)
        at = np.linspace(0.0, 1.6, alarm_n, endpoint=False, dtype=np.float32)
        notes = [(0.0, 523.25), (0.22, 659.25), (0.44, 783.99), (0.68, 1046.50)]
        sig = np.zeros(alarm_n, dtype=np.float32)
        for start_s, freq in notes:
            mask = at >= start_s
            dt = at[mask] - start_s
            env = np.minimum(1.0, dt / 0.015) * np.exp(-dt * 4.5)
            tone = (0.75 * np.sin(2 * np.pi * freq * dt) + 0.25 * np.sin(2 * np.pi * freq * 2 * dt)) * env
            sig[mask] += tone * 0.45
        _write_wav(p, np.column_stack([sig, sig]))

    return out_dir
