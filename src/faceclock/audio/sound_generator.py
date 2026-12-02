"""Procedural seamless-looping stereo WAV generator for ambient soundscapes & wake-up alarm."""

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


def _seamless_crossfade(audio: np.ndarray, fade_samples: int = 22050) -> np.ndarray:
    """Crossfade tail into head so a loop repeats with zero click."""
    n = len(audio)
    fade = min(fade_samples, n // 4)
    out = audio[: n - fade].copy()
    alpha = np.linspace(0.0, 1.0, fade, dtype=np.float32)[:, None]
    out[:fade] = out[:fade] * alpha + audio[n - fade :] * (1.0 - alpha)
    return out


def _lowpass(x: np.ndarray, alpha: float) -> np.ndarray:
    """Fast 1-pole IIR low-pass filter on (N, 2) stereo float32 array."""
    y = np.empty_like(x)
    prev = x[0].copy()
    a = np.float32(alpha)
    b = np.float32(1.0 - alpha)
    for i in range(len(x)):
        prev = a * x[i] + b * prev
        y[i] = prev
    return y


def _pinkish_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    """Generate warm stereo pink-tinted noise via multi-stage IIR."""
    white = rng.standard_normal((n, 2)).astype(np.float32)
    # Sum 3 low-passed bands for smooth 1/f-like spectrum
    b1 = _lowpass(white, 0.04) * 0.55
    b2 = _lowpass(white, 0.18) * 0.30
    b3 = _lowpass(white, 0.45) * 0.15
    mix = b1 + b2 + b3
    peak = max(1e-5, float(np.max(np.abs(mix))))
    return (mix / peak) * 0.55


def _write_wav(path: Path, stereo: np.ndarray) -> None:
    clipped = np.clip(stereo, -0.98, 0.98)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def ensure_all_sounds(sounds_dir: Path | None = None) -> Path:
    """Generate any missing ambient WAV files + wake-up chime."""
    out_dir = sounds_dir or resolve_sounds_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(202612)

    dur_s = 12
    n = SAMPLE_RATE * dur_s + 22050
    t = np.linspace(0.0, n / SAMPLE_RATE, n, endpoint=False, dtype=np.float32)[:, None]

    # 1. White Noise (warm velvety pink/white blend)
    p = out_dir / "white_noise.wav"
    if not p.exists():
        _write_wav(p, _seamless_crossfade(_pinkish_noise(n, rng) * 0.72))

    # 2. Ocean & Pier (slow surf swells + gentle water lap)
    p = out_dir / "ocean_pier.wav"
    if not p.exists():
        surf = _lowpass(rng.standard_normal((n, 2)).astype(np.float32), 0.06)
        swell = 0.45 + 0.50 * (0.5 + 0.5 * np.sin(2.0 * np.pi * 0.12 * t))
        lap = _lowpass(rng.standard_normal((n, 2)).astype(np.float32), 0.22) * (
            0.18 + 0.12 * np.sin(2.0 * np.pi * 0.45 * t)
        )
        ocean = surf * swell * 1.4 + lap * 0.35
        ocean /= max(1e-5, float(np.max(np.abs(ocean)))) * 1.4
        _write_wav(p, _seamless_crossfade(ocean))

    # 3. Fireplace (deep hearth rumble + random wood crackles)
    p = out_dir / "fireplace.wav"
    if not p.exists():
        rumble = _lowpass(rng.standard_normal((n, 2)).astype(np.float32), 0.025) * 1.6
        crackles = np.zeros((n, 2), dtype=np.float32)
        for _ in range(140):
            idx = int(rng.integers(0, n - 1200))
            amp = float(rng.uniform(0.15, 0.55))
            decay = np.exp(-np.linspace(0, 8, 900, dtype=np.float32))[:, None]
            burst = rng.standard_normal((900, 2)).astype(np.float32) * decay * amp
            crackles[idx : idx + 900] += burst
        fire = rumble + _lowpass(crackles, 0.45) * 0.75
        fire /= max(1e-5, float(np.max(np.abs(fire)))) * 1.45
        _write_wav(p, _seamless_crossfade(fire))

    # 4. Book Library (ultra-soft room tone + distant rain + subtle page turns)
    p = out_dir / "library.wav"
    if not p.exists():
        air = _lowpass(rng.standard_normal((n, 2)).astype(np.float32), 0.03) * 0.65
        distant_rain = _lowpass(rng.standard_normal((n, 2)).astype(np.float32), 0.15) * 0.22
        rustle = np.zeros((n, 2), dtype=np.float32)
        for _ in range(8):
            idx = int(rng.integers(0, n - 8000))
            env = np.hanning(7000).astype(np.float32)[:, None]
            rustle[idx : idx + 7000] += _lowpass(rng.standard_normal((7000, 2)).astype(np.float32), 0.35) * env * 0.28
        lib = air + distant_rain + rustle
        lib /= max(1e-5, float(np.max(np.abs(lib)))) * 1.9
        _write_wav(p, _seamless_crossfade(lib))

    # 5. Coffee Shop (warm murmur + soft steam + distant clinks)
    p = out_dir / "coffee_shop.wav"
    if not p.exists():
        murmur = _lowpass(rng.standard_normal((n, 2)).astype(np.float32), 0.08)
        mod = 0.65 + 0.35 * np.sin(2.0 * np.pi * 0.25 * t) * np.cos(2.0 * np.pi * 0.17 * t)
        cafe = murmur * mod * 1.15
        for _ in range(18):
            idx = int(rng.integers(0, n - 6000))
            ct = np.linspace(0, 0.13, 5500, dtype=np.float32)[:, None]
            freq = float(rng.uniform(1600.0, 2900.0))
            chime = np.sin(2 * np.pi * freq * ct) * np.exp(-ct * 26.0) * 0.09
            cafe[idx : idx + 5500] += chime
        cafe /= max(1e-5, float(np.max(np.abs(cafe)))) * 1.5
        _write_wav(p, _seamless_crossfade(cafe))

    # 6. Gentle Rain
    p = out_dir / "rain.wav"
    if not p.exists():
        rain = _lowpass(rng.standard_normal((n, 2)).astype(np.float32), 0.28) * 0.65
        rain += _lowpass(rng.standard_normal((n, 2)).astype(np.float32), 0.05) * 0.55
        rain /= max(1e-5, float(np.max(np.abs(rain)))) * 1.5
        _write_wav(p, _seamless_crossfade(rain))

    # 7. Eye-Closed Wake-Up Alarm (crisp ascending 4-note chime)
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
        stereo_alarm = np.column_stack([sig, sig])
        _write_wav(p, stereo_alarm)

    return out_dir
