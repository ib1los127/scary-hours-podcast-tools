"""WAV I/O and simple mixing helpers. Sample rate defaults to 48 kHz, matching the house mixes."""
from __future__ import annotations
import wave
from pathlib import Path
import numpy as np

SR = 48000


def write_wav(path, x, sr=SR):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(pcm.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return path


def read_wav(path, sr=SR):
    """Return float32 mono at `sr` via ffmpeg, so stereo and odd rates just work."""
    import subprocess
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True, check=True,
    )
    return np.frombuffer(r.stdout, dtype=np.float32).copy()


def rms(x, floor=1e-9):
    m = np.abs(x) > 1e-4
    if not np.any(m):
        return floor
    return float(np.sqrt((x[m] ** 2).mean()))


def db(x):
    return 20 * np.log10(x + 1e-12)


def put(buf, x, t, g=1.0, sr=SR):
    i = int(round(t * sr))
    x = np.asarray(x, dtype=np.float32) * g
    n = max(0, min(len(x), len(buf) - i))
    if i >= 0 and n > 0:
        buf[i:i + n] += x[:n]
    return buf
