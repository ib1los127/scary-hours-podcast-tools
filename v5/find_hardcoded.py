#!/usr/bin/env python3
"""List every hard-coded absolute path in the pipeline, grouped by path, with file:line.

usage: find_hardcoded.py /workspace/video-editor/restream-1210 [--prefix /workspace/]

Use the list to replace each one with a CFG[...] lookup (see ve_config.py). Run it again
afterwards: the goal is an empty list outside stream JSON files.
Skips backups (bak-*, *.bak*), work/ and frames/.
"""
import os, re, sys
from collections import defaultdict

root = sys.argv[1] if len(sys.argv) > 1 else "."
prefix = sys.argv[sys.argv.index("--prefix") + 1] if "--prefix" in sys.argv else "/workspace/"
pat = re.compile(re.escape(prefix) + r"[^\s'\"\)\],;]*")
SKIP_DIRS = {"work", "frames", "__pycache__"}
hits = defaultdict(list)
for d, dirs, files in os.walk(root):
    dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith("bak")]
    for fn in files:
        if ".bak" in fn or not fn.endswith((".py", ".sh")):
            continue
        p = os.path.join(d, fn)
        with open(p, errors="replace") as f:
            for n, line in enumerate(f, 1):
                for m in pat.findall(line):
                    hits[m].append(f"{os.path.relpath(p, root)}:{n}")
total = sum(len(v) for v in hits.values())
print(f"{total} hard-coded paths, {len(hits)} distinct\n")
for path, where in sorted(hits.items(), key=lambda kv: -len(kv[1])):
    print(f"{len(where):3}  {path}")
    for w in where:
        print(f"       {w}")
