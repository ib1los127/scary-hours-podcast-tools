#!/usr/bin/env python3
"""sync_map: scan a whole recording once and write where it is safe to cut.

This is the missing step behind the Dec 10 failure: after the camera froze at
1:08:08-1:08:30, Restream's own recording ran with sound about 400 ms late, and every
check compared clips with that same faulty source, so they passed.

Run it once per new recording, before picking any moments:

    VE_STREAM=streams/<name>.json python sync_map.py            # every 30 s, 30 s windows
    VE_STREAM=... python sync_map.py --step 60 --win 60 --jobs 4

It writes work/syncmap_<name>.json and prints a short table:
  - baseline_ms : the stream's own "in sync" reading (taken from the most common strong
                  reading unless lip_baseline_ms is set in the stream file)
  - windows     : lag, strength and verdict (ok / off / weak) for each window
  - steps       : places where the offset jumps by more than step_alarm_ms
  - freezes     : frozen-camera runs of 0.5 s or more
  - safe        : stretches where every strong reading is in sync and nothing froze.
                  Cut only inside these. gates_extra.py gate 36 fails any clip that
                  reaches outside them.
"""
import argparse, json, os, subprocess, sys, tempfile, time
from multiprocessing import Pool
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lipcore as lc
from ve_config import load

# v5.1: the first test on the Dec 10 stream flagged 715 "freezes" at 0.25, because a still
# talking head moves less than that. A real freeze is a repeated frame, so the default is now
# much tighter, with a smaller margin. Both can be set per stream (freeze_diff, freeze_pad_s).
FREEZE_DIFF = 0.05     # mean abs diff (0-255) at small size; repeated frames sit near 0
FREEZE_MIN = 15        # frames (0.5 s)
FREEZE_PAD = 0.5       # seconds kept clear around a freeze


def duration(src):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", src], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def measure_window(args):
    src, t, win, crop, model = args
    with tempfile.TemporaryDirectory() as td:
        sub = os.path.join(td, "w.mkv")
        # cut picture and sound in ONE decode, so both start at the same instant
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", src, "-t", f"{win:.3f}",
                        "-vf", f"crop={crop}", "-c:v", "ffv1", "-c:a", "pcm_s16le", sub], check=True)
        w, h = crop.split(":")[:2]
        mo = lc.mouth_series(sub, f"{w}:{h}:0:0", win, model)
        env = lc.envelope(sub, win)
    mo100, cov = lc.to_100hz(mo)
    x = lc.xcorr(mo100, env, 1500)
    x.pop("curve")
    x.update(t=round(t, 2), face=round(cov, 3))
    return x


def freezes(src, crop, fps=30):
    """Frozen-camera runs over the whole source, one fast low-res decode."""
    w, h = 64, 72
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-an", "-vf",
                          f"crop={crop},scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                         stdout=subprocess.PIPE)
    return freeze_runs(p.stdout, w * h, fps)


def freeze_runs(stream, frame_bytes, fps=30):
    prev, i, run_start, runs = None, 0, None, []
    while True:
        b = stream.read(frame_bytes)
        if len(b) < frame_bytes:
            break
        f = np.frombuffer(b, np.uint8).astype(np.int16)
        if prev is not None:
            still = np.abs(f - prev).mean() < FREEZE_DIFF
            if still and run_start is None:
                run_start = i - 1
            elif not still and run_start is not None:
                if i - run_start >= FREEZE_MIN:
                    runs.append([round(run_start / fps, 2), round(i / fps, 2)])
                run_start = None
        prev, i = f, i + 1
    if run_start is not None and i - run_start >= FREEZE_MIN:
        runs.append([round(run_start / fps, 2), round(i / fps, 2)])
    return runs


def baseline_from(windows, first_s=600):
    """The stream's own "in sync" reading. Taken from the first 10 minutes, like the Dec 10
    calibration, because a long out-of-sync stretch later on would otherwise win the vote."""
    def centre(ws):
        lags = np.array([w["lag_ms"] for w in ws if lc.strong(w)], float)
        if len(lags) < 3:
            return None
        core = lags[np.abs(lags - np.median(lags)) <= 100]
        return int(round(np.median(core)))
    start = windows[0]["t"] if windows else 0
    b = centre([w for w in windows if w["t"] < start + first_s])
    if b is None:
        b = centre(windows)
        if b is not None:
            print("WARNING: fewer than 3 strong readings in the first 10 minutes; baseline taken from the whole stream")
    if b is not None and not 0 <= b <= 120:
        print(f"WARNING: baseline {b} ms is far from the usual +55 ms; check the opening by eye, "
              "or set lip_baseline_ms in the stream file")
    return b


def classify(windows, base, tol):
    for w in windows:
        w["verdict"] = {"ok": "ok", "off": "off", "unmeasurable": "weak"}[lc.judge(w, base, tol)]
    return windows


def find_steps(windows, alarm):
    st, last = [], None
    for w in windows:
        if not lc.strong(w):
            continue
        if last is not None and abs(w["lag_ms"] - last["lag_ms"]) > alarm:
            st.append(dict(between=[last["t"], w["t"]], from_ms=last["lag_ms"], to_ms=w["lag_ms"]))
        last = w
    return st


def safe_stretches(windows, win, frz, total, min_len=5.0):
    """Runs of ok windows; a weak window counts only between two ok windows. Freezes cut runs."""
    v = [w["verdict"] for w in windows]
    good = []
    for i, w in enumerate(windows):
        if v[i] == "ok":
            good.append(True)
        elif v[i] == "weak":
            prev_ok = i > 0 and v[i - 1] == "ok"
            next_ok = i + 1 < len(v) and v[i + 1] == "ok"
            good.append(prev_ok and next_ok)
        else:
            good.append(False)
    spans, start = [], None
    for i, w in enumerate(windows):
        if good[i] and start is None:
            start = w["t"]
        if (not good[i]) and start is not None:
            spans.append([start, windows[i - 1]["t"] + win])
            start = None
    if start is not None:
        spans.append([start, min(windows[-1]["t"] + win, total)])
    # trim overlaps between a good window and a following bad window
    bad = [[w["t"], w["t"] + win] for i, w in enumerate(windows) if not good[i]]
    bad += [[a - FREEZE_PAD, b + FREEZE_PAD] for a, b in frz]
    return [[round(a, 2), round(b, 2)] for a, b in subtract(spans, bad) if b - a >= min_len]


def subtract(spans, holes):
    out = spans
    for ha, hb in holes:
        nxt = []
        for a, b in out:
            if hb <= a or ha >= b:
                nxt.append([a, b])
                continue
            if ha > a:
                nxt.append([a, ha])
            if hb < b:
                nxt.append([hb, b])
        out = nxt
    return out


def hms(s):
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stream")
    ap.add_argument("--step", type=float, default=30)
    ap.add_argument("--win", type=float, default=30)
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    ap.add_argument("--start", type=float, default=0)
    ap.add_argument("--end", type=float)
    a = ap.parse_args()
    cfg = load(a.stream)
    global FREEZE_DIFF, FREEZE_PAD
    FREEZE_DIFF = float(cfg.get("freeze_diff", FREEZE_DIFF))
    FREEZE_PAD = float(cfg.get("freeze_pad_s", FREEZE_PAD))
    src, crop, model = cfg["src"], cfg["camera_crop"], cfg["face_model"]
    total = duration(src)
    end = min(a.end or total, total)
    ts = list(np.arange(a.start, end - a.win + 1e-6, a.step))
    t0 = time.time()
    print(f"[{time.strftime('%H:%M:%S')}] {len(ts)} windows of {a.win:.0f} s, {a.jobs} at a time", flush=True)
    with Pool(a.jobs) as pool:
        windows = pool.map(measure_window, [(src, float(t), a.win, crop, model) for t in ts])
    print(f"[{time.strftime('%H:%M:%S')}] lips done in {time.time() - t0:.0f} s; scanning freezes", flush=True)
    frz = freezes(src, crop)
    base = cfg["lip_baseline_ms"]
    if base is None:
        base = baseline_from(windows)
        if base is None:
            raise SystemExit("too few strong readings to set a baseline; set lip_baseline_ms in the stream file")
    windows = classify(windows, base, cfg["lip_tol_ms"])
    out = dict(stream=cfg["name"], src=src, made=time.strftime("%Y-%m-%d %H:%M"), step=a.step, win=a.win,
               baseline_ms=base, tol_ms=cfg["lip_tol_ms"], windows=windows,
               steps=find_steps(windows, cfg["step_alarm_ms"]), freezes=frz,
               freeze_diff=FREEZE_DIFF, freeze_pad_s=FREEZE_PAD,
               safe=safe_stretches(windows, a.win, frz, end))
    os.makedirs(os.path.dirname(cfg["sync_map"]), exist_ok=True)
    with open(cfg["sync_map"], "w") as f:
        json.dump(out, f, indent=1)
    print(f"baseline {base} ms (in sync = {base} ± {cfg['lip_tol_ms']} ms)")
    for w in windows:
        flag = "" if w["verdict"] == "ok" else f"  <-- {w['verdict']}"
        print(f"  {hms(w['t'])}  lag {w['lag_ms']:+5d} ms  r {w['r']:.2f}  face {w['face']:.2f}{flag}")
    if out["steps"]:
        print("WARNING: the offset changes during this stream. Check a few seconds on each side by eye "
              "before trusting which side is in sync.")
    for s in out["steps"]:
        print(f"STEP between {hms(s['between'][0])} and {hms(s['between'][1])}: {s['from_ms']:+d} -> {s['to_ms']:+d} ms")
    for fa, fb in frz:
        print(f"FREEZE {hms(fa)}-{hms(fb)} ({fb - fa:.1f} s)")
    print("SAFE TO CUT:")
    for sa, sb in out["safe"]:
        print(f"  {hms(sa)} - {hms(sb)}")
    print(f"wrote {cfg['sync_map']} in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
