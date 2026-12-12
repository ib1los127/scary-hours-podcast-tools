#!/usr/bin/env python3
"""ve.py: one command for the clip pipeline, built for speed. Replaces make.sh, make_timed.sh and batch.sh.

    VE_STREAM=streams/restream-2026-12-10.json python ve.py final c3 c4 c6
    VE_STREAM=...                                python ve.py proxy c6      # fast preview of the cut
    VE_STREAM=...                                python ve.py times c3 c4   # where the time went

What makes it faster than make.sh
  1. One-pass encode (ve_encode.py). On stand-in clips: 2.2-2.4x faster than two-pass slow, same quality.
  2. Skips steps whose inputs did not change. Change only the audio and the frames are not rebuilt;
     change only a caption and the audio is not remixed. Each step's inputs are listed in STEPS below.
  3. Clips build side by side, but at most `encode_slots` encodes run at once (default 1), so
     encodes never fight over the cores the way they did on Dec 10 (~8 min per clip in parallel).
  4. Cheap checks first. gates_extra.py (seconds) runs before gates.py (with the lip check, about a
     minute). If a cheap check fails, the slow ones are skipped and the clip goes straight back to fixing.
  5. `proxy` makes a small 540x960 preview in a fraction of the time, so the host can approve the cut
     before the full build, instead of waiting for a polished render that may be re-cut anyway.
  6. Every step is timed into work/<clip>/timings.jsonl; `ve.py times` prints the table.

Rules kept as they were: the same build.py, audio.py and gates.py are called with the same arguments;
no speech recognition is added; gates still measure the finished file.
"""
import argparse, glob, hashlib, json, os, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ve_config, ve_encode  # noqa: E402

# step -> files whose change forces the step to re-run ({K} = clip). Paths are relative to the pipe folder.
STEPS = {
    "build": ["build.py", "bottoms.py", "spec.py", "lib/*.py", "cuts_locked.json", "work/{K}/plan*.json"],
    "audio": ["audio.py", "spec.py", "work/{K}/timeline.json", "sfx/*"],
    "encode": ["work/{K}/video_ll.mkv"],
    "mux": ["work/{K}/video.mp4", "work/{K}/mix_final.wav"],
}
OUTPUTS = {"build": ["work/{K}/video_ll.mkv", "work/{K}/timeline.json"],
           "audio": ["work/{K}/mix_final.wav"],
           "encode": ["work/{K}/video.mp4"],
           "mux": ["work/{K}/final.mp4"]}
CHECK_ONLY = {"names_off_screen", "usernames", "curse_words", "bitrate_mbps", "lip_baseline_ms",
              "lip_tol_ms", "step_alarm_ms", "bilabial_target_ms", "encode_slots", "parallel_clips",
              "always_full_gates", "deliver_dir", "sync_map"}
RUN_ID = time.strftime("%Y%m%d-%H%M%S")
BIG = 20 * 1024 * 1024   # files over 20 MB are keyed by size+mtime instead of hashing every byte


def file_key(path):
    st = os.stat(path)
    if st.st_size > BIG:
        return f"{st.st_size}:{st.st_mtime_ns}"
    with open(path, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()


class Clip:
    def __init__(self, cfg, K, log=print):
        self.cfg, self.K, self.pipe, self.log = cfg, K, cfg["pipe"], log
        self.W = os.path.join(self.pipe, "work", K)
        os.makedirs(self.W, exist_ok=True)
        self.cache_file = os.path.join(self.W, ".ve_cache.json")
        self.cache = json.load(open(self.cache_file)) if os.path.exists(self.cache_file) else {}

    def p(self, rel):
        return os.path.join(self.pipe, rel.format(K=self.K))

    def key(self, step, extra=""):
        h = hashlib.sha1((step + extra).encode())
        for pat in STEPS.get(step, []):
            for f in sorted(glob.glob(self.p(pat))):
                h.update(f.encode()); h.update(file_key(f).encode())
        if step in ("build", "audio"):   # stream settings that only the checks read do not force a rebuild
            h.update(json.dumps({k: v for k, v in self.cfg.items()
                                 if not k.startswith("_") and k not in CHECK_ONLY},
                                sort_keys=True, default=str).encode())
        return h.hexdigest()

    def fresh(self, step, extra=""):
        outs = [self.p(o) for o in OUTPUTS.get(step, [])]
        return all(os.path.exists(o) for o in outs) and self.cache.get(step) == self.key(step, extra)

    def done(self, step, extra=""):
        self.cache[step] = self.key(step, extra)
        json.dump(self.cache, open(self.cache_file, "w"), indent=1)

    def timed(self, step, fn, skipped=False):
        t0 = time.time()
        ok = True
        if not skipped:
            try:
                fn()
            except subprocess.CalledProcessError as e:
                ok = False
                self.log(f"[{self.K}] {step} FAILED: {e}")
        dt = time.time() - t0
        with open(os.path.join(self.W, "timings.jsonl"), "a") as f:
            f.write(json.dumps(dict(run=RUN_ID, t=time.strftime("%F %T"), clip=self.K, step=step,
                                    sec=round(dt, 2), skipped=skipped, ok=ok)) + "\n")
        self.log(f"[{self.K}] {step:12} {'skipped (unchanged)' if skipped else f'{dt:6.1f} s'}"
                 + ("" if ok else "  FAILED"))
        if not ok:
            raise SystemExit(f"{self.K}: {step} failed")

    def run(self, args, **kw):
        subprocess.run(args, cwd=self.pipe, check=True, **kw)


ENCODE_SLOTS = None


def make(clip, profile, force, gates=True):
    cfg, K, W = clip.cfg, clip.K, clip.W
    py = cfg.get("python", sys.executable)
    for step, cmd in (("build", [py, "build.py", K, "full"]), ("audio", [py, "audio.py", K])):
        skip = not force and clip.fresh(step)
        clip.timed(step, lambda c=cmd: clip.run(c), skipped=skip)
        if not skip:
            clip.done(step)
    if profile == "proxy":
        out, final = os.path.join(W, "proxy_video.mp4"), os.path.join(W, "proxy.mp4")
    else:
        out, final = os.path.join(W, "video.mp4"), os.path.join(W, "final.mp4")
    master = os.path.join(W, "video_ll.mkv")
    if cfg.get("build_writes_final") and profile != "proxy":
        clip.log(f"[{K}] encode       done inside build.py (tee)")
    else:
        skip = profile != "proxy" and not force and clip.fresh("encode", profile)

        def enc():
            with ENCODE_SLOTS, LockFile(os.path.join(cfg["pipe"], "work", ".encode.lock")):
                ve_encode.encode(master, out, profile)
        clip.timed("encode", enc, skipped=skip)
        if not skip and profile != "proxy":
            clip.done("encode", profile)
    clip.timed("mux", lambda: ve_encode.mux(out, os.path.join(W, "mix_final.wav"), final))
    if profile == "proxy" or not gates:
        clip.log(f"[{K}] ready: {final}")
        return dict(clip=K, file=final, gates="not run")
    # cheap checks first
    res = {}
    def g_extra():
        r = subprocess.run([py, os.path.join(HERE, "gates_extra.py"), K, final], cwd=cfg["pipe"],
                           env={**os.environ, "VE_STREAM": cfg["_file"]}, capture_output=True, text=True)
        open(os.path.join(W, "gates_extra.txt"), "w").write(r.stdout + r.stderr)
        res["extra"] = ((r.stdout + r.stderr).strip().splitlines() or ["(no output)"])[-1]
        res["extra_ok"] = r.returncode in (0, 2)   # 2 = nothing failed, some gate could not run
    clip.timed("gates_quick", g_extra)
    if not res["extra_ok"] and not cfg.get("always_full_gates"):
        clip.log(f"[{K}] quick checks failed ({res['extra']}); slow checks skipped. See {W}/gates_extra.txt")
        return dict(clip=K, file=final, gates="quick checks failed: " + res["extra"])
    def g_full():
        r = subprocess.run([py, "gates.py", K, final], cwd=cfg["pipe"], capture_output=True, text=True)
        open(os.path.join(W, "gates.txt"), "w").write(r.stdout)
        open(os.path.join(W, "gates.err"), "w").write(r.stderr)
        res["full"] = (r.stdout.strip().splitlines() or ["(no output)"])[-1]
    clip.timed("gates_full", g_full)
    return dict(clip=K, file=final, gates=f"quick: {res['extra']} | full: {res['full']}")


class LockFile:
    """Cross-process lock (fcntl), so two ve.py runs never encode at the same time either."""
    def __init__(self, path):
        self.path = path
    def __enter__(self):
        import fcntl
        self.f = open(self.path, "w"); fcntl.flock(self.f, fcntl.LOCK_EX); return self
    def __exit__(self, *a):
        import fcntl
        fcntl.flock(self.f, fcntl.LOCK_UN); self.f.close()


def times(cfg, clips):
    rows = []
    for K in clips:
        f = os.path.join(cfg["pipe"], "work", K, "timings.jsonl")
        if os.path.exists(f):
            lines = [json.loads(x) for x in open(f)]
            run = lines[-1].get("run") if lines else None
            last = {r["step"]: r for r in lines if r.get("run") == run}
            rows.append((K, last))
    steps = ["build", "audio", "encode", "mux", "gates_quick", "gates_full"]
    print("clip  " + "".join(f"{s:>12}" for s in steps) + f"{'total':>9}")
    for K, last in rows:
        cells, tot = [], 0
        for s in steps:
            r = last.get(s)
            if not r: cells.append(f"{'-':>12}")
            elif r["skipped"]: cells.append(f"{'cached':>12}")
            else: cells.append(f"{r['sec']:>11.1f}s"); tot += r["sec"]
        print(f"{K:5} " + "".join(cells) + f"{tot:>8.1f}s")


def main():
    global ENCODE_SLOTS
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["final", "proxy", "times"])
    ap.add_argument("clips", nargs="+")
    ap.add_argument("--force", action="store_true", help="rebuild every step even if nothing changed")
    ap.add_argument("--profile", default=None, help="final (default), nvenc on the host PC, slow2pass for comparison")
    ap.add_argument("--no-gates", action="store_true")
    a = ap.parse_args()
    cfg = ve_config.load()
    if a.cmd == "times":
        return times(cfg, a.clips)
    ENCODE_SLOTS = threading.Semaphore(int(cfg.get("encode_slots", 1)))
    lock = threading.Lock()
    def log(msg):
        with lock: print(msg, flush=True)
    profile = "proxy" if a.cmd == "proxy" else (a.profile or cfg.get("encode_profile", "final"))
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=int(cfg.get("parallel_clips", 2))) as ex:
        futs = [ex.submit(make, Clip(cfg, K, log), profile, a.force, not a.no_gates) for K in a.clips]
        results = []
        for f in futs:
            try: results.append(f.result())
            except SystemExit as e: results.append(dict(clip="?", file="", gates=str(e)))
    print(f"\n{len(a.clips)} clip(s) in {time.time()-t0:.1f} s")
    for r in results:
        print(f"  {r['clip']}: {r['gates']}  {r['file']}")
    if a.cmd != "proxy":
        times(cfg, a.clips)


if __name__ == "__main__":
    main()
