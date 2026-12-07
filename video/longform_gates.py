#!/usr/bin/env python3
"""longform_gates.py - automatic checks on a FINISHED long-form video file (rulebook Part E).

Usage:
  python3 video/longform_gates.py VIDEO.mp4 [--profile PROFILE] [--sidecar plan.json]
         [--json out.json] [--max-silence S] [--max-visual-gap S] [--visual-thr N]

Profiles (what the video is):
  episode   16:9 full episode / debate stream cut for YouTube (default). Visual change at least every 20 s.
  review    16:9 debate-review video. Same numbers as episode.
  explainer 16:9 or vertical animated explainer. Visual change at least every 2.5 s (Part C / TikTok-native rule).

Measured on the file itself (no plan needed): L01 container, L02 orientation, L03 loudness and true peak,
L04 cold open (sound and picture within 1 s of frame 1), L05 dead-air gap, L06 visual-change cadence,
L07 black frames, L08 ending tail, L13 host long-form intro present, whole, and placed after the cold-open hook (4-30 s).
Measured only if a sidecar JSON is given (the editor writes it from the plan; the script checks the numbers, not the
words): L09 hook-promise line ends by 15 s, L10 re-hook at least every 3 min, L11 chapters, L12 end-screen room.
Sidecar example:
  {"promise_line_end_s": 11.8, "rehooks_s": [95, 240, 410], "chapters": [{"t": 0, "title": "The claim"}, ...],
   "end_screen_reserved_s": 20}
A check with no sidecar prints SKIP and is NOT counted as a pass. Exit code 0 = no FAIL, 1 = at least one FAIL.
It never alters audio or video and never measures a noise floor (host rule 2026-12-03 6:05 AM ET).
"""
import argparse, json, os, re, subprocess, sys
from pathlib import Path
import numpy as np

def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)

def probe(f):
    r = run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_type,codec_name,width,height,avg_frame_rate,sample_rate,channels',
             '-of', 'json', f])
    return json.loads(r.stdout)

def loudness(f):
    r = run(['ffmpeg', '-hide_banner', '-nostats', '-i', f, '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-']).stderr
    s = r[r.rindex('Summary:'):]
    i = float(re.search(r'I:\s+(-?[\d.]+) LUFS', s).group(1))
    tp = float(re.search(r'Peak:\s+(-?[\d.]+) dBFS', s[s.index('True peak'):]).group(1))
    return i, tp

def silences(f, db, dmin):
    r = run(['ffmpeg', '-hide_banner', '-nostats', '-i', f, '-vn', '-af', f'silencedetect=n={db}dB:d={dmin}', '-f', 'null', '-']).stderr
    st = [float(x) for x in re.findall(r'silence_start: (-?[\d.]+)', r)]
    en = [(float(a), float(b)) for a, b in re.findall(r'silence_end: ([\d.]+) \| silence_duration: ([\d.]+)', r)]
    out = []
    for k, s in enumerate(st):
        if k < len(en):
            out.append((max(0.0, s), en[k][0]))
        else:
            out.append((max(0.0, s), None))  # runs to the end
    return out

def black(f):
    r = run(['ffmpeg', '-hide_banner', '-nostats', '-i', f, '-an', '-vf', 'blackdetect=d=0.5:pix_th=0.10', '-f', 'null', '-']).stderr
    return [(float(a), float(b)) for a, b in re.findall(r'black_start:([\d.]+) black_end:([\d.]+)', r)]

def frames(f, fps=5, w=64, h=36):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', f, '-an', '-vf', f'fps={fps},scale={w}:{h}:flags=area,format=gray',
                          '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    buf = p.stdout.read(); p.wait()
    n = len(buf) // (w * h)
    return np.frombuffer(buf[:n * w * h], dtype=np.uint8).reshape(n, h, w).astype(np.float32), fps


INTRO = os.environ.get('LONGFORM_INTRO', '')

def intro_frames(W, H, fps=5):
    """The host's 6 s intro, letterboxed onto the video's frame size, as 64x36 gray frames (same sampling as frames())."""
    vf = f'scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,fps={fps},scale=64:36:flags=area,format=gray'
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', INTRO, '-an', '-vf', vf, '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    buf = p.stdout.read(); p.wait()
    n = len(buf) // (64 * 36)
    return np.frombuffer(buf[:n * 64 * 36], dtype=np.uint8).reshape(n, 36, 64).astype(np.float32)

def find_intro(fr, fps, W, H, search_s=120):
    """Slide the intro's frame sequence over the first search_s seconds; return (start_s, mean_abs_diff) of the best match."""
    it = intro_frames(W, H, fps); n = len(it); best = (None, 1e9)
    for i in range(0, min(len(fr) - n, int(search_s * fps)) + 1):
        d = float(np.abs(fr[i:i + n] - it).mean())
        if d < best[1]: best = (i / fps, d)
    return best

def visual_events(a, fps, thr):
    """A visual change = mean abs luma difference vs the last reference frame above thr (catches cuts, zooms, new cards)."""
    ev = [0.0]; ref = a[0]
    for i in range(1, len(a)):
        if np.abs(a[i] - ref).mean() > thr:
            ev.append(i / fps); ref = a[i]
    return ev

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video'); ap.add_argument('--profile', default='episode', choices=['episode', 'review', 'explainer'])
    ap.add_argument('--sidecar'); ap.add_argument('--json')
    ap.add_argument('--max-silence', type=float, default=None); ap.add_argument('--max-visual-gap', type=float, default=None)
    ap.add_argument('--visual-thr', type=float, default=3.0, help='mean luma diff (0-255) on a 64x36 frame that counts as a change')
    a = ap.parse_args()
    F = a.video
    res = []
    def add(i, name, status, detail): res.append({'id': i, 'name': name, 'status': status, 'detail': detail})

    pr = probe(F); dur = float(pr['format']['duration'])
    v = next(s for s in pr['streams'] if s['codec_type'] == 'video'); au = next((s for s in pr['streams'] if s['codec_type'] == 'audio'), None)
    W, H = int(v['width']), int(v['height'])
    ok = v['codec_name'] in ('h264', 'hevc', 'av1', 'vp9') and au and au['codec_name'] in ('aac', 'opus', 'mp3') and int(au['sample_rate']) >= 44100 and dur >= 25
    add('L01', 'container: H.264/HEVC video + AAC audio >=44.1 kHz, length >= 25 s (end-screen minimum)', 'PASS' if ok else 'FAIL',
        f"{v['codec_name']} {W}x{H}, audio {au and au['codec_name']} {au and au['sample_rate']} Hz, {dur:.1f} s")
    horiz = W >= H
    if a.profile == 'explainer':
        add('L02', 'orientation (explainer: vertical or 16:9 both allowed)', 'PASS', f'{W}x{H}' + ('' if horiz else ' vertical; over 3 min so YouTube treats it as a normal video, not a Short; consider a 16:9 layout for YouTube'))
    else:
        good = horiz and H >= 1080 and abs(W / H - 16 / 9) < 0.02
        add('L02', 'orientation: 16:9 and at least 1080p for YouTube long-form', 'PASS' if good else 'FAIL', f'{W}x{H}')

    I, TP = loudness(F)
    add('L03', 'loudness -14 LUFS (+-1.0) and true peak <= -1.0 dBTP on the final file', 'PASS' if abs(I + 14) <= 1.0 and TP <= -1.0 else 'FAIL', f'{I:.1f} LUFS, true peak {TP:.1f} dBTP')

    sil = silences(F, -40, 1.0)
    head = [s for s in sil if s[0] < 1.0]
    first_black = [b for b in black(F) if b[0] < 0.5]
    fr, fps = frames(F)
    luma0 = float(fr[0].mean()) if len(fr) else 0
    cold_ok = not head and not first_black and luma0 > 8
    add('L04', 'cold open: sound and a non-black picture inside the first 1 s, no silent or black lead-in', 'PASS' if cold_ok else 'FAIL',
        f'first frame mean luma {luma0:.0f}/255, silent lead-in: {head[0] if head else "none"}, black lead-in: {first_black[0] if first_black else "none"}')

    maxs = a.max_silence if a.max_silence is not None else (2.5 if a.profile != 'explainer' else 2.0)
    gaps = [(s, (e if e is not None else dur)) for s, e in sil]
    gaps = [(s, e, e - s) for s, e in gaps if (e - s) > maxs and e < dur - 0.01]  # a trailing gap is judged in L08
    add('L05', f'dead air: no stretch with no sound at all (below -40 dBFS) longer than {maxs:.1f} s (cut it; natural pauses stay)', 'PASS' if not gaps else 'FAIL',
        'none' if not gaps else '; '.join(f'{s:.1f}-{e:.1f}s ({d:.1f}s)' for s, e, d in gaps[:8]))

    maxv = a.max_visual_gap if a.max_visual_gap is not None else (2.5 if a.profile == 'explainer' else 20.0)
    ev = visual_events(fr, fps, a.visual_thr)
    pts = ev + [dur]
    vg = [(pts[i], pts[i + 1], pts[i + 1] - pts[i]) for i in range(len(pts) - 1)]
    bad = [g for g in vg if g[2] > maxv + 1.0 / fps]
    add('L06', f'visual change (cut, zoom, new card or graphic) at least every {maxv:.1f} s', 'PASS' if not bad else 'FAIL',
        f'{len(ev)} changes, median gap {np.median([g[2] for g in vg]):.1f} s, longest {max(g[2] for g in vg):.1f} s' + ('' if not bad else '; stretches: ' + '; '.join(f'{s:.1f}-{e:.1f}s' for s, e, d in bad[:8])))

    bl = [b for b in black(F) if b[0] > 0.5 and b[1] < dur - 1.0]
    add('L07', 'no black frames longer than 0.5 s mid-video', 'PASS' if not bl else 'FAIL', 'none' if not bl else '; '.join(f'{s:.1f}-{e:.1f}s' for s, e in bl[:8]))

    tail = [s for s in sil if s[1] is None or s[1] >= dur - 0.05]
    tail_len = (dur - tail[0][0]) if tail else 0.0
    tail_black = [b for b in black(F) if b[1] >= dur - 0.2]
    tl_b = (dur - tail_black[0][0]) if tail_black else 0.0
    add('L08', 'ending: no more than 3 s of silence or black at the very end (end fast after the payoff; end-screen room is a separate item)',
        'PASS' if max(tail_len, tl_b) <= 3.0 else 'FAIL', f'silent tail {tail_len:.1f} s, black tail {tl_b:.1f} s')


    if not INTRO or not Path(INTRO).is_file():
        add('L13', 'host long-form intro present in full, starting 4-30 s in',
            'SKIP', 'set LONGFORM_INTRO to the intro video path to run this check; not measured, not a pass')
    else:
        st, dd = find_intro(fr, fps, W, H)
        if st is None: add('L13', 'host long-form intro present', 'FAIL', 'video too short to hold it')
        else:
            found = dd < 10.0
            placed = 4.0 <= st <= 30.0
            add('L13', 'host long-form intro present in full, starting 4-30 s in (cold-open hook first, then the 6 s intro; not at 0:00)',
                'PASS' if found and placed else 'FAIL',
                (f'best match at {st:.1f} s (frame difference {dd:.1f}/255)' + ('' if found else ' = NOT FOUND; intro missing, cut short or recolored') + ('' if placed or not found else '; wrong placement: must start 4-30 s in')))

    sc = json.load(open(a.sidecar)) if a.sidecar else None
    def need(i, name):
        add(i, name, 'SKIP', 'no sidecar plan given; not measured, not a pass')
    if sc and 'promise_line_end_s' in sc:
        p = float(sc['promise_line_end_s']); add('L09', 'hook-promise line (what the viewer gets, said or shown) ends by 15 s', 'PASS' if p <= 15 else 'FAIL', f'{p:.1f} s')
    else: need('L09', 'hook-promise line ends by 15 s')
    if sc and 'rehooks_s' in sc:
        t = sorted([0.0] + [float(x) for x in sc['rehooks_s']] + [dur]); g = max(t[i + 1] - t[i] for i in range(len(t) - 1))
        lim = 120 if a.profile == 'explainer' else 180
        add('L10', f're-hook (new open loop, twist, escalation) at least every {lim//60} min', 'PASS' if g <= lim else 'FAIL', f'{len(sc["rehooks_s"])} re-hooks, longest stretch without one {g:.0f} s')
    else: need('L10', 're-hook at least every 3 min')
    if sc and 'chapters' in sc:
        ch = [float(c['t']) for c in sc['chapters']]; good = len(ch) >= 3 and ch[0] == 0 and ch == sorted(ch) and all(ch[i + 1] - ch[i] >= 10 for i in range(len(ch) - 1)) and dur - ch[-1] >= 10
        add('L11', 'chapters: first at 0:00, at least 3, ascending, each >= 10 s (YouTube help)', 'PASS' if good else 'FAIL', f'{len(ch)} chapters: ' + ', '.join(f'{int(x//60)}:{int(x%60):02d}' for x in ch))
    else: need('L11', 'chapters valid for YouTube')
    if sc and 'end_screen_reserved_s' in sc:
        e = float(sc['end_screen_reserved_s']); add('L12', 'last 5-20 s reserved for the end screen (no key content in it)', 'PASS' if 5 <= e <= 20 and dur - e > 10 else 'FAIL', f'{e:.0f} s reserved')
    else: need('L12', 'end-screen room reserved')

    fails = [r for r in res if r['status'] == 'FAIL']
    for r in res: print(f"{r['id']} {r['status']:4} {r['name']}\n      {r['detail']}")
    print(f"\nSUMMARY: {sum(r['status']=='PASS' for r in res)} pass, {len(fails)} fail, {sum(r['status']=='SKIP' for r in res)} skipped (not measured) | profile={a.profile} | {F}")
    if a.json: json.dump({'file': F, 'profile': a.profile, 'results': res}, open(a.json, 'w'), indent=1)
    sys.exit(1 if fails else 0)

if __name__ == '__main__':
    main()
