"""Synthesized trolling-video SFX, harvested from troll8/audio2.py (the last complete mixer).

The vine boom, alert, slam/thud, chime/bell, whoosh, deeper boom and pop are
deterministic given SEED=11, the same seed used on troll-alpha-omega v7–v10.
A 1 kHz curse-word bleep comes from d02-render/build_omit_v8_audio.py
(host, 3:14 AM ET Dec 3).

Use the WAV files in sfx/troll-synth/ for drop-in mixing, or call these
functions when you need a custom duration or to place a hit on a timeline.
"""
from __future__ import annotations
import math
import numpy as np

SR = 48000
SEED = 11
_rng = np.random.default_rng(SEED)


def reset_rng(seed=SEED):
    global _rng
    _rng = np.random.default_rng(seed)
    return _rng


def tt(d, sr=SR):
    return np.arange(int(d * sr)) / sr


def boom(d=1.4, sr=SR, rng=None):
    """Deeper cinematic boom (used less than vine in the trolling cuts)."""
    rng = rng or _rng
    t = tt(d, sr)
    f = 34 + 70 * np.exp(-t * 9)
    ph = 2 * np.pi * np.cumsum(f) / sr
    x = np.sin(ph) * np.exp(-t * 3.0) * np.minimum(1, t / 0.003)
    x = np.tanh(2.2 * x)
    n = rng.standard_normal(len(t))
    k = np.ones(60) / 60
    n = np.convolve(n, k, "same") * np.exp(-t * 30) * 3
    return (x + 0.5 * n).astype(np.float32)


def vine(d=0.9, sr=SR, rng=None):
    """Vine-boom: 46–300 Hz pitch-drop sine, tanh-saturated, with a noise click.

    Rulebook (trolling v3 learnings): this is the freeze hit. Gain 1.0 at the
    freeze point, typically followed 0.30 s later by slam().
    """
    rng = rng or _rng
    t = tt(d, sr)
    f = 46 + 260 * np.exp(-t * 38) + 40 * np.exp(-t * 6)
    ph = 2 * np.pi * np.cumsum(f) / sr
    x = np.tanh(5.0 * np.sin(ph)) * np.exp(-t * 4.2) * np.minimum(1, t / 0.002)
    x += 0.35 * np.tanh(3 * np.sin(2 * ph * 0.5 + 0.7)) * np.exp(-t * 7)
    n = rng.standard_normal(len(t))
    n = np.convolve(n, np.ones(24) / 24, "same") * np.exp(-t * 45) * 2.5
    return (np.tanh(1.6 * (x + 0.5 * n))).astype(np.float32)


def alert(d=0.5, sr=SR):
    """1180/780 Hz two-tone square blip. Used instead of vine on some freezes (gain ~0.55)."""
    t = tt(d, sr)
    f = np.where((t * 8) % 2 < 1, 1180, 780)
    ph = 2 * np.pi * np.cumsum(f) / sr
    x = np.sign(np.sin(ph)) * 0.45 + np.sin(ph) * 0.55
    env = np.minimum(1, t / 0.004) * np.minimum(1, (d - t) / 0.03)
    return (x * env * 0.8).astype(np.float32)


def slam(d=0.25, sr=SR):
    """Short thud/slam that lands 0.30 s after the vine or alert (gain ~0.45)."""
    t = tt(d, sr)
    f = 160 * np.exp(-t * 14) + 60
    ph = 2 * np.pi * np.cumsum(f) / sr
    return (np.sin(ph) * np.exp(-t * 14)).astype(np.float32)


thud = slam


def pop(f0=700, d=0.09, sr=SR):
    t = tt(d, sr)
    f = f0 * (1 + 1.5 * np.exp(-t * 60))
    ph = 2 * np.pi * np.cumsum(f) / sr
    return (np.sin(ph) * np.exp(-t * 35)).astype(np.float32)


def bell(freq=523.25, d=1.0, sr=SR):
    """Single chime partial. The house closer uses four of these a fifth apart."""
    t = tt(d, sr)
    return ((np.sin(2 * np.pi * freq * t) + 0.4 * np.sin(2 * np.pi * freq * 2.01 * t))
            * np.exp(-t * 4) * np.minimum(1, t / 0.004)).astype(np.float32)


def chime_cadence(sr=SR):
    """C5–E5–G5–C6 bells at 0, 90, 180, 270 ms, as used under the closer card."""
    offsets = [(523.25, 0.0), (659.25, 0.09), (783.99, 0.18), (1046.5, 0.27)]
    n = int((0.27 + 1.0) * sr)
    buf = np.zeros(n, np.float32)
    for freq, dt in offsets:
        x = bell(freq, 1.0, sr)
        i = int(round(dt * sr))
        buf[i:i + len(x)] += x[: max(0, len(buf) - i)]
    peak = np.abs(buf).max() or 1
    return (buf / peak * 0.9).astype(np.float32)


def whoosh(d=0.45, sr=SR, rng=None):
    rng = rng or _rng
    t = tt(d, sr)
    n = rng.standard_normal(len(t))
    lp = np.convolve(n, np.ones(40) / 40, "same")
    return (lp * np.sin(np.pi * t / d) ** 2 * 3).astype(np.float32)


def bleep(d=0.261, freq=1000.0, fade=0.008, amp=0.25, sr=SR):
    """1 kHz curse-word bleep (d02 omit-v8: 17.964–18.225 s, 8 ms fades).

    When applying over speech, set amp to speech_rms * sqrt(2) so the tone
    matches the ducked line. This canned WAV uses a fixed −12 dBFS-ish amp.
    """
    n = int(round(d * sr))
    t = np.arange(n) / sr
    tone = (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32)
    nf = max(1, int(round(fade * sr)))
    env = np.ones(n, np.float32)
    env[:nf] = np.linspace(0, 1, nf, dtype=np.float32)
    env[-nf:] = np.linspace(1, 0, nf, dtype=np.float32)
    return tone * env


def apply_bleep(x, t0, t1, sr=SR, fade=0.008, freq=1000.0):
    """Replace x[t0:t1] with a 1 kHz tone at the replaced region's RMS * sqrt(2)."""
    stereo = x.ndim == 2
    i0, i1 = int(round(t0 * sr)), int(round(t1 * sr))
    sl = x[i0:i1]
    rms = float(np.sqrt((sl ** 2).mean()) + 1e-12)
    n = i1 - i0
    t = np.arange(n) / sr
    tone = (rms * math.sqrt(2.0) * np.sin(2 * np.pi * freq * t)).astype(np.float32)
    nf = max(1, int(round(fade * sr)))
    env = np.ones(n, np.float32)
    env[:nf] = np.linspace(0, 1, nf, dtype=np.float32)
    env[-nf:] = np.linspace(1, 0, nf, dtype=np.float32)
    tone *= env
    if stereo:
        x[i0:i1] = np.stack([tone, tone], 1)
    else:
        x[i0:i1] = tone
    return x, rms
