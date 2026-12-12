# Video Editor tool v5: faster clips

v5 keeps your build.py, audio.py and gates.py and your rules (no speech recognition, gates
measure the finished file). It replaces make.sh, make_timed.sh and batch.sh with one command and
adds the speed changes in SPEED.md. Run it beside the current make.sh on one clip first and compare.

## Files
- ve.py           the one command: `final`, `proxy`, `times`
- ve_encode.py    every encode setting; one-pass profile; tee command for build.py
- ve_config.py    reads the stream file (paths, names, numbers) so nothing is typed into scripts
- sync_map.py     once per stream: where sound and lips agree, freezes, and SAFE TO CUT stretches
- gates_extra.py  quick finished-file checks (36, 35b, 22b, 27b, 31b), run before gates.py
- lipcore.py      the lip-vs-sound maths without hard-coded paths (used by sync_map.py)
- find_hardcoded.py  lists every /workspace/ path still typed into a script
- GATES-SPEEDUP.md   five edits that make gates.py faster without changing any check
- SPEED.md        where the time went on Dec 10 and what each change saves

## Per recording (once)
1. Copy stream.example.json to streams/<name>.json and fill in src, transcript, pipe, names.
2. `VE_STREAM=streams/<name>.json python sync_map.py` and pick clips only inside SAFE TO CUT.

## Per batch
- Preview the cuts for the host:  `VE_STREAM=... python ve.py proxy c3 c4 c6`
  (540x960, no gates; send these for "is this the right cut?" before the full build)
- Full build: `VE_STREAM=... python ve.py final c3 c4 c6`
- Where the time went: `VE_STREAM=... python ve.py times c3 c4 c6`
- `--force` rebuilds everything; `--profile nvenc` on the host's PC (not tested); `--profile slow2pass` = old make.sh encode.

## Optional: write the master and the final in one pass (fastest, 2.7x on stand-ins)
In build.py, where the ffv1 encoder is started, replace its command with:
```python
import ve_encode
enc = subprocess.Popen(ve_encode.tee_cmd(W, H, 30, f'{WD}/video_ll.mkv', f'{WD}/video.mp4'), stdin=subprocess.PIPE)
```
then set `"build_writes_final": true` in the stream file so ve.py skips its own encode.
build.py must still write rgb24 frames to enc.stdin exactly as it does now.

## Tidying (the inventory lists older copies)
Keep restream-1210/ (clips) and goat-explainer/ (explainers) as the only live pipelines. Move
d02-render/, clipcue/, clip4-render/, mary-clip/, minor-wife-clip/, chain-clip/, nov26/, nov29/,
work/restream-1201/, work/restream-1202/ and explainers/ into an archive folder, after copying the
two things still used from them (the YuNet model in clip4-render/models/ and the gates notes).
Then one gates.py, one lip check and one encode file serve every pipeline. Not done yet: turning
bottoms.py (one function per clip) into templates filled from a small JSON file per clip needs the
file itself, which I have not seen.
