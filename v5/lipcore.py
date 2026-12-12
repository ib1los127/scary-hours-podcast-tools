#!/usr/bin/env python3
"""lipcore: the lips-vs-sound measurement from lipgate.py, with no paths inside.

Same method as gate 34 (mediapipe inner-lip opening vs the 300-3000 Hz speech envelope,
detrended cross-correlation). Lag > 0 means sound is later than lips.
lipgate.py, sync_map.py and any future check import it from here, so the method only
lives in one file.
"""
import subprocess
import numpy as np
from scipy.signal import butter, sosfiltfilt

FPS = 30
RMIN, MARGIN = 0.25, 0.08


def mouth_series(video, crop, dur, model, ss=0.0):
    """Inner-lip opening / face height per frame (NaN where no face). crop = 'w:h:x:y'."""
    import mediapipe as mp
    from mediapipe.tasks import python as mpt
    from mediapipe.tasks.python import vision
    cw, ch = [int(v) for v in crop.split(":")[:2]]
    h = 480
    w = int(round(cw * h / ch / 2)) * 2
    cmd = ["ffmpeg", "-v", "error"]
    if ss:
        cmd += ["-ss", f"{ss:.3f}"]
    cmd += ["-i", video, "-t", f"{dur:.3f}", "-an", "-vf", f"crop={crop},scale={w}:{h}",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (w * h * 3)
    fr = np.frombuffer(raw, np.uint8)[: n * w * h * 3].reshape(n, h, w, 3)
    lm = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=mpt.BaseOptions(model_asset_path=model),
        running_mode=vision.RunningMode.VIDEO, num_faces=1))
    mo = np.full(n, np.nan)
    for i in range(n):
        r = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,
                                         data=np.ascontiguousarray(fr[i])), int(i * 1000 / FPS))
        if r.face_landmarks:
            L = r.face_landmarks[0]
            P = lambda k: np.array([L[k].x * w, L[k].y * h])
            mo[i] = np.mean([np.linalg.norm(P(a) - P(b)) for a, b in ((13, 14), (82, 87), (312, 317))]) \
                / np.linalg.norm(P(10) - P(152))
    lm.close()
    return mo


def envelope(video, dur, ss=0.0):
    """300-3000 Hz loudness in dB, 10 ms steps (100 per second)."""
    cmd = ["ffmpeg", "-v", "error"]
    if ss:
        cmd += ["-ss", f"{ss:.3f}"]
    cmd += ["-i", video, "-t", f"{dur:.3f}", "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]
    a = subprocess.run(cmd, capture_output=True, check=True).stdout
    return envelope_from_samples(np.frombuffer(a, np.float32).astype(np.float64))


def envelope_from_samples(x, sr=16000):
    x = sosfiltfilt(butter(4, [300, 3000], btype="band", fs=sr, output="sos"), x)
    hop = sr // 100
    m = len(x) // hop
    return 20 * np.log10(np.sqrt((x[: m * hop].reshape(m, hop) ** 2).mean(1)) + 1e-12)


def to_100hz(mo):
    """Fill face gaps and resample a 30 fps mouth series onto the 100 Hz envelope grid."""
    n = len(mo)
    valid = ~np.isnan(mo)
    tv = np.arange(n) / FPS
    if valid.sum() <= 10:
        return np.zeros(int(n * 100 / FPS)), float(valid.mean()) if n else 0.0
    ta = np.arange(int(n * 100 / FPS)) / 100
    return np.interp(ta, tv, np.interp(tv, tv[valid], mo[valid])), float(valid.mean())


def xcorr(mo100, env, maxlag_ms):
    m = min(len(mo100), len(env))
    V, A = np.asarray(mo100[:m], float), np.asarray(env[:m], float)
    k = max(3, min(101, (m // 2) * 2 - 1))

    def z(s):
        s = s - np.convolve(s, np.ones(k) / k, "same")
        return (s - s.mean()) / (s.std() + 1e-9)

    A = z(np.clip(A, np.percentile(A, 10), None))
    V = z(V)
    L = maxlag_ms // 10
    res = []
    for lag in range(-L, L + 1):
        if lag > 0:
            a, b = V[: m - lag], A[lag:]
        elif lag < 0:
            a, b = V[-lag:], A[: m + lag]
        else:
            a, b = V, A
        c = np.corrcoef(a, b)[0, 1] if len(a) > 2 else np.nan
        res.append((lag * 10, c))
    res = np.array(res)
    res[np.isnan(res[:, 1]), 1] = -1
    return summ(res)


def summ(res):
    i = res[:, 1].argmax()
    far = res[np.abs(res[:, 0] - res[i, 0]) > 200, 1]
    return dict(lag_ms=int(res[i, 0]), r=round(float(res[i, 1]), 3),
                r_far=round(float(far.max()) if len(far) else -1, 3), curve=res)


def strong(x):
    return x["r"] >= RMIN and x["r"] - x["r_far"] >= MARGIN


def judge(x, target, tol):
    if not strong(x):
        return "unmeasurable"
    return "ok" if abs(x["lag_ms"] - target) <= tol else "off"
