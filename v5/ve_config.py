#!/usr/bin/env python3
"""ve_config: one place for every path and per-stream number.

Today about 65 /workspace/... paths are typed into the scripts, so a new recording
means editing many files, and a file that gets missed silently reads the old stream.
With this module each stream gets one small JSON file (copy stream.example.json),
and every script reads it:

    from ve_config import CFG          # uses $VE_STREAM
    SRC = CFG['src']

or on the command line:  VE_STREAM=streams/restream-2026-12-12.json ./make_timed.sh c1

Loading fails loudly if the file or the source recording is missing, so a script can
never fall back to an old stream without anyone noticing.
"""
import json, os, sys

DEFAULTS = {
    "lip_baseline_ms": None,      # None = take it from the stream's sync map
    "lip_tol_ms": 45,
    "step_alarm_ms": 80,
    "bilabial_target_ms": -128,
    "names_off_screen": [],
    "usernames": [],
    "curse_words": [],
    "bitrate_mbps": [5.6, 20.0],   # gate 31: above the 5.6 Mb/s fallback, at most 20 Mb/s
    "camera_crop": "640:720:0:0",
    "encode_profile": "final",    # final | nvenc (host PC only) | slow2pass (old make.sh)
    "encode_slots": 1,            # encodes allowed at once
    "parallel_clips": 2,          # clips built side by side
    "build_writes_final": False,  # True once build.py uses ve_encode.tee_cmd
    "freeze_diff": 0.05,          # sync map: a "freeze" is a repeated frame (mean diff below this)
    "freeze_pad_s": 0.5,          # sync map: seconds kept clear around each freeze
    "g36_mode": "warn",           # gate 36: warn (advisory) | fail (blocks delivery)
}
REQUIRED = ["name", "src", "pipe"]


def load(path=None):
    path = path or os.environ.get("VE_STREAM")
    if not path:
        raise SystemExit("ve_config: set VE_STREAM=/path/to/stream.json (copy stream.example.json)")
    with open(path) as f:
        cfg = {**DEFAULTS, **json.load(f)}
    missing = [k for k in REQUIRED if not cfg.get(k)]
    if missing:
        raise SystemExit(f"ve_config: {path} is missing {missing}")
    if not os.path.exists(cfg["src"]):
        raise SystemExit(f"ve_config: source recording not found: {cfg['src']}")
    cfg.setdefault("work", os.path.join(cfg["pipe"], "work"))
    cfg.setdefault("sync_map", os.path.join(cfg["work"], f"syncmap_{cfg['name']}.json"))
    cfg["_file"] = os.path.abspath(path)
    return cfg


class _Lazy(dict):
    """CFG loads on first use, so importing this module never fails by itself."""
    def _ensure(self):
        if not self:
            self.update(load())
    def __getitem__(self, k):
        self._ensure(); return super().__getitem__(k)
    def get(self, k, d=None):
        self._ensure(); return super().get(k, d)


CFG = _Lazy()

if __name__ == "__main__":
    c = load(sys.argv[1] if len(sys.argv) > 1 else None)
    for k, v in c.items():
        print(f"{k:20} {v}")
