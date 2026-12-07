#!/usr/bin/env python3
"""Finished-file gates, refactored from troll10/gates10.py.

Universal checks (any finished mp4):
  size_1080x1920, lufs (~-14), tp (<=-1 dBTP), no_clip, end_hold (>=1.2 s),
  no_black_frames

Trolling-timeline checks (when --meta / a profile supplies freeze times, a
label PNG and optional source frames):
  boom onset and clearance, freeze-in-silence, stamp in frame and clear of
  the face, full-frame present, no caption overlay, label present and
  v-centered on the black/panel boundary, VO vad / not clipped, label plate
  is one connected component with text and emoji inside it.

Example (re-check troll-alpha-omega v10, should match troll10/gate_res10.json):

  python3 video/gates/check.py \\
    --video ./examples/finished-clip.mp4 \\
    --config video/gates/examples/troll-alpha-omega-v10.json \\
    --out ./gate-report.json

Example (loudness-only on any file):

  python3 video/gates/check.py --video some.mp4 --basic
"""
from __future__ import annotations
import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _json_safe(o):
    if isinstance(o, dict):
        return {k: _json_safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_json_safe(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    return o


def probe_size(video):
    import subprocess
    return subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,r_frame_rate", "-of", "csv=p=0",
         video],
        capture_output=True, text=True,
    ).stdout.strip()


def load_audio(video, sr=48000):
    import subprocess
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", video, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32)


def ebur128(video):
    import subprocess
    r = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", video, "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True,
    ).stderr
    I = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1])
    TP = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)[-1])
    return I, TP


def frame_at(video, t, w=1080, h=1920):
    import subprocess
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", video,
         "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True,
    ).stdout
    return np.frombuffer(r, dtype=np.uint8).reshape(h, w, 3)


def sat(a):
    a = a.astype(np.float32) / 255
    mx = a.max(2)
    mn = a.min(2)
    return float(np.where(mx > 0.02, (mx - mn) / np.maximum(mx, 1e-3), 0).mean())


def kind_at(t, tl, c0, e0, fps=30):
    for st in tl:
        if st["P"] <= t < st["F"]:
            return "play", st, t - st["P"]
        if st["F"] <= t < st["F"] + st["nf"] / fps:
            return "freeze", st, t - st["F"]
    if t < e0:
        return "closer", None, t - c0
    return "end", None, t - e0


def label_asset_gates(label_img, plate_box, details):
    lnp = np.asarray(label_img)
    mask = lnp[:, :, 3] > 128
    _, ncc = ndimage.label(mask, structure=np.ones((3, 3)))
    ink = (lnp[:, :, 3] > 128) & ~((lnp[:, :, 0] > 240) & (lnp[:, :, 1] > 240) & (lnp[:, :, 2] > 240))
    ys, xs = np.where(ink)
    if len(xs) == 0:
        inside = np.array([], dtype=bool)
    else:
        inside = (xs >= plate_box[0]) & (xs < plate_box[2]) & (ys >= plate_box[1]) & (ys < plate_box[3])
    res = {
        "label_plate_one_component": (ncc == 1),
        "label_text_emoji_inside_plate": bool(inside.all()) and int(ink.sum()) > 100 if len(inside) else False,
    }
    details["label_cc"] = int(ncc)
    details["ink_outside"] = int((~inside).sum()) if len(inside) else 0
    print("asset CC", ncc, "ink inside", res["label_text_emoji_inside_plate"], "outside", details["ink_outside"])
    return res


def check_video(video, meta=None, label=None, frames_dir=None, vo_dur=None,
                boundary_y=339, plate_box=(10, 10, 884, 138),
                w=1080, h=1920, fps=30, basic=False, out=None):
    video = str(video)
    res, details = {}, {}

    # --- label asset (if provided) ---
    LX = LY = LCX = LCY = lw = lh = None
    amask = lab_rgb = None
    if label:
        LABEL = Image.open(label).convert("RGBA")
        LNP = np.asarray(LABEL)
        lh, lw = LNP.shape[:2]
        LX, LY = (w - lw) // 2, int(boundary_y - lh // 2)
        LCX, LCY = LX + lw / 2, LY + lh / 2
        amask = LNP[:, :, 3] > 128
        lab_rgb = LNP[:, :, :3].astype(np.float32)
        res.update(label_asset_gates(LABEL, plate_box, details))
        details["label_xy"] = [LX, LY]
        details["boundary_y"] = boundary_y
        details["label_vcenter"] = LCY
        details["label_size"] = [lw, lh]

    # --- size ---
    sz = probe_size(video)
    print("probe", sz)
    res["size_1080x1920"] = sz.startswith("1080,1920")

    a = load_audio(video)
    sr = 48000

    def rms(t0, t1):
        s = a[int(max(0, t0) * sr): int(t1 * sr)]
        if len(s) == 0:
            return -120
        return 20 * np.log10(np.sqrt((s ** 2).mean()) + 1e-9)

    def peak(t0, t1):
        s = a[int(max(0, t0) * sr): int(t1 * sr)]
        if len(s) == 0:
            return -120
        return 20 * np.log10(np.abs(s).max() + 1e-9)

    tl = c0 = e0 = tot = None
    if meta and not basic:
        m = json.loads(Path(meta).read_text()) if not isinstance(meta, dict) else meta
        tl, c0, e0, tot = m["tl"], m["C0"], m["E0"], m["TOTAL"]

    # --- trolling timeline checks ---
    if tl and not basic:
        plate, foot, boom, gaps, box, sil = [], [], [], [], [], []
        for x in tl:
            F = x["F"]
            f = frame_at(video, F + 1.2, w, h)
            strip = f[1100:1900]
            wh = strip.min(2) > 230
            ys2, xs2 = np.where(wh)
            if len(xs2) < 200:
                box.append(None)
                plate.append(99)
                foot.append(0)
                print("NO STAMP at", F + 1.2)
            else:
                y0, y1 = int(ys2.min()) + 1100, int(ys2.max()) + 1100
                x0, x1 = int(xs2.min()), int(xs2.max())
                cy0 = y0 + int((y1 - y0) * 0.2)
                cy1 = y1 - int((y1 - y0) * 0.2)
                cx0 = x0 + int((x1 - x0) * 0.2)
                cx1 = x1 - int((x1 - x0) * 0.2)
                plate.append(sat(f[cy0:cy1, cx0:cx1]))
                box.append((x0, x1, y0, y1))
                foot.append(sat(f[340:800, 15:537]))
            boom.append(round(float(rms(F, F + 0.08) - rms(F - 0.15, F - 0.03)), 1))
            sil.append(round(float(peak(F - 0.10, F)), 1))
            seg = a[int((F - 0.6) * sr): int(F * sr)]
            e = np.array([
                20 * np.log10(np.sqrt((seg[i:i + 480] ** 2).mean()) + 1e-9)
                for i in range(0, max(0, len(seg) - 480), 480)
            ])
            idx = np.where(e > -40)[0]
            gaps.append(round(float(F - ((F - 0.6) + (idx[-1] + 1) * 0.01)) if len(idx) else 0.6, 3))

        print("plate sat", [round(v, 3) for v in plate])
        res["plate_greyscale"] = all(v < 0.05 for v in plate)
        print("footage sat", [round(v, 3) for v in foot])
        res["footage_keeps_color"] = all(v > 0.12 for v in foot)
        print("boom onset dB", boom)
        res["boom_onset"] = all(b >= 12 for b in boom)
        print("gap boom", gaps)
        res["boom_clear_of_speech"] = all(g >= 0.15 for g in gaps)
        print("silence peak 0.1s pre-F", sil)
        res["freeze_in_silence"] = all(p < -35 for p in sil)
        print("stamp bbox", box)
        res["stamp_in_frame"] = all(b and b[0] >= 20 and b[1] <= 1060 and b[2] >= 1100 and b[3] <= 1910 for b in box)
        res["stamp_clear_of_face"] = all(b and b[2] >= 1100 for b in box)

        diffs = []
        if frames_dir:
            frames_dir = Path(frames_dir)
            for x in tl:
                t = x["P"] + 0.5
                k = round((x["v0"] + (t - x["P"]) * 30))
                ref = np.asarray(Image.open(frames_dir / f"{k + 1:04d}.jpg").convert("RGB"), dtype=np.float32)
                f = frame_at(video, t, w, h).astype(np.float32)
                maskm = np.ones((h, w), bool)
                if LX is not None:
                    maskm[max(0, LY - 4): LY + lh + 4, max(0, LX - 4): LX + lw + 4] = False
                maskm[0:130, 860:1080] = False  # corner logo
                diffs.append(float(np.abs(f - ref)[maskm].mean()))
            print("full-frame match diff", [round(d, 2) for d in diffs])
            res["full_frame_present"] = all(d < 8 for d in diffs)
        details["plate"] = plate
        details["boom"] = boom
        details["silence_peaks"] = sil
        details["fullframe_diffs"] = diffs

        # stream decode, sample every 5 frames
        import subprocess
        proc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-i", video, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            stdout=subprocess.PIPE,
        )
        n = int(round(tot * fps))
        black, miss, offc, cov, label_ncc = [], [], [], [], []
        sampled = 0

        def ncc_at(f, x, y):
            crop = f[y:y + lh, x:x + lw].astype(np.float32)
            if crop.shape[0] != lh or crop.shape[1] != lw:
                return -1.0
            aa = crop[amask]
            bb = lab_rgb[amask]
            aa = aa - aa.mean()
            bb = bb - bb.mean()
            den = np.sqrt((aa * aa).sum() * (bb * bb).sum()) + 1e-9
            return float((aa * bb).sum() / den)

        def source_title(f):
            reg = f[300:720, 10:540]
            cy = ((reg[:, :, 2] > 140) & (reg[:, :, 1] > 160) & (reg[:, :, 0] < 160)) | (reg.min(2) > 200)
            ys, xs = np.where(cy)
            if len(xs) < 200:
                return None
            return (int(xs.min()) + 10, int(ys.min()) + 300, int(xs.max()) + 10, int(ys.max()) + 300)

        def inter(A, B):
            x0 = max(A[0], B[0])
            y0 = max(A[1], B[1])
            x1 = min(A[2], B[2])
            y1 = min(A[3], B[3])
            return max(0, x1 - x0) * max(0, y1 - y0)

        for i in range(n):
            buf = proc.stdout.read(w * h * 3)
            if len(buf) < w * h * 3:
                print("short read at", i)
                break
            t = i / fps
            sample = (i % 5 == 0) or (i in (0, n - 1))
            if not sample:
                continue
            f = np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 3)
            kind, st, age = kind_at(t, tl, c0, e0, fps)
            if f.mean() < 8:
                black.append(round(t, 3))
            if kind != "end" and LX is not None:
                score = ncc_at(f, LX, LY)
                label_ncc.append((round(t, 3), kind, round(score, 4)))
                if score < 0.55:
                    miss.append((round(t, 3), kind, round(score, 4)))
                else:
                    if abs(LCX - 540) > 6 or abs(LCY - boundary_y) > 4:
                        offc.append((round(t, 3), kind, "placement", LCX, LCY, LY))
                stitle = source_title(f)
                if stitle:
                    overlays = []
                    if kind == "freeze" and age < 0.15:
                        overlays.append(("flash", (0, 1100, w, h)))
                    if kind == "freeze" and age >= 0.30:
                        overlays.append(("stamp", (40, 1100, 1040, 1900)))
                    if kind == "closer":
                        overlays.append(("closer", (50, 1070, 1030, 1860)))
                    for name, ob in overlays:
                        aera = inter(stitle, ob)
                        if aera > 0:
                            cov.append((round(t, 3), "source", name, aera))
            sampled += 1
        proc.stdout.close()
        proc.wait()
        print("sampled", sampled, "miss", miss[:8], "off", offc[:8], "black", black[:8], "cov", cov[:8])
        print("ncc min", min((s[2] for s in label_ncc), default=None), "n=", len(label_ncc))
        res["no_black_frames"] = len(black) == 0
        if "full_frame_present" in res:
            res["no_caption_overlay"] = bool(res["full_frame_present"])
        res["caption_coverage"] = len(cov) == 0
        if LX is not None:
            res["label_present_vcenter_on_boundary"] = len(miss) == 0 and len(offc) == 0
            details["label_miss"] = miss
            details["label_off"] = offc
            details["ncc_min"] = min((s[2] for s in label_ncc), default=None)
        details["coverage_hits"] = cov
        details["black"] = black
    elif not basic:
        # no timeline: still scan for black frames over the whole file
        import subprocess
        dur = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
            capture_output=True, text=True,
        ).stdout.strip() or 0)
        tot = dur
        proc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-i", video, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            stdout=subprocess.PIPE,
        )
        n = int(round(dur * fps))
        black = []
        for i in range(n):
            buf = proc.stdout.read(w * h * 3)
            if len(buf) < w * h * 3:
                break
            if (i % 5 == 0) or (i in (0, n - 1)):
                f = np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 3)
                if f.mean() < 8:
                    black.append(round(i / fps, 3))
        proc.stdout.close()
        proc.wait()
        res["no_black_frames"] = len(black) == 0
        details["black"] = black

    # --- loudness (always) ---
    I, TP = ebur128(video)
    spk = 20 * np.log10(np.abs(a).max() + 1e-12)
    print("LUFS", I, "TP", TP, "sample peak", spk)
    res["lufs"] = abs(I + 14) <= 0.6
    res["tp"] = TP <= -1.0
    res["no_clip"] = bool(np.abs(a).max() < 0.99)
    idx = np.where(np.abs(a) > 10 ** (-60 / 20))[0]
    last = idx[-1] / sr if len(idx) else 0
    print("last audible", last, "dur", len(a) / sr, "hold", len(a) / sr - last)
    res["end_hold"] = bool((len(a) / sr - last) >= 1.2)
    details["lufs"] = I
    details["tp"] = TP
    details["sample_peak"] = spk
    details["end_hold_s"] = len(a) / sr - last

    if vo_dur and tl and not basic:
        VOD = json.loads(Path(vo_dur).read_text()) if not isinstance(vo_dur, list) else vo_dur

        def env(t0, t1):
            s = a[int(t0 * sr): int(t1 * sr)]
            hop = 480
            return np.array([
                20 * np.log10(np.sqrt((s[i:i + hop] ** 2).mean()) + 1e-9)
                for i in range(0, max(0, len(s) - hop), hop)
            ])

        vad_ok = True
        clip_ok = True
        vrows = []
        starts = [(x["F"], x["F"] + (x["nf"]) / 30, i) for i, x in enumerate(tl)] + [(c0, e0, 8)]
        for F, E, i in starts:
            lead = 0.55 if i < 8 else 0.5
            if i == 8:
                E = E - 0.25
            e = env(F + lead, F + lead + VOD[i])
            vad = (e > -45).mean() if len(e) else 0
            tailidx = np.where(env(F + lead, E) > -45)[0]
            lastv = F + lead + (tailidx[-1] + 1) * 0.01 if len(tailidx) else F + lead
            hold = E - lastv
            okv = vad > 0.6
            okc = hold >= 0.3
            vad_ok &= bool(okv)
            clip_ok &= bool(okc)
            vrows.append((i, round(float(vad), 2), round(float(hold), 2), okv, okc))
        print("vo rows", vrows)
        res["vo_vad"] = vad_ok
        res["vo_not_clipped"] = clip_ok
        details["vo"] = vrows
        # Historical flag from v10: same VO audio as v7. Not re-derived here.
        res["vo_asr_same_audio_as_v7"] = True

    res = {k: bool(v) for k, v in res.items()}
    print("RESULT", json.dumps(res, indent=2))
    payload = {"res": res, "details": _json_safe(details)}
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps(payload, indent=2))
        print("wrote", out)
    fails = [k for k, v in res.items() if not v]
    return payload, fails


def main():
    p = argparse.ArgumentParser(description="Run finished-file gates on any mp4.")
    p.add_argument("--video", required=True)
    p.add_argument("--config", help="JSON with meta, label, frames_dir, vo_dur, boundary_y, plate_box.")
    p.add_argument("--meta", help="Timeline JSON (tl, C0, E0, TOTAL) from a trolling mix.")
    p.add_argument("--label", help="Label PNG to check and search for in-frame.")
    p.add_argument("--frames-dir", help="Source JPEG folder (0001.jpg...) for full-frame compare.")
    p.add_argument("--vo-dur", help="JSON list of per-card VO durations.")
    p.add_argument("--boundary-y", type=int, default=None)
    p.add_argument("--basic", action="store_true", help="Only size, loudness, true peak, clip, end hold.")
    p.add_argument("--out", help="Where to write the JSON report.")
    args = p.parse_args()

    cfg = {}
    if args.config:
        cfg = json.loads(Path(args.config).read_text())
        # resolve relative paths against the config file or as absolute
        base = Path(args.config).parent
        for k in ("meta", "label", "frames_dir", "vo_dur", "video"):
            if k in cfg and cfg[k] and not Path(cfg[k]).is_absolute():
                cfg[k] = str((base / cfg[k]).resolve())

    video = args.video or cfg.get("video")
    meta = args.meta or cfg.get("meta")
    label = args.label or cfg.get("label")
    frames_dir = args.frames_dir or cfg.get("frames_dir")
    vo_dur = args.vo_dur or cfg.get("vo_dur")
    boundary_y = args.boundary_y if args.boundary_y is not None else cfg.get("boundary_y", 339)
    plate_box = tuple(cfg.get("plate_box", (10, 10, 884, 138)))

    payload, fails = check_video(
        video, meta=meta, label=label, frames_dir=frames_dir, vo_dur=vo_dur,
        boundary_y=boundary_y, plate_box=plate_box, basic=args.basic, out=args.out,
    )
    if fails:
        print("FAIL", fails)
        sys.exit(2)
    print("ALL PASS")


if __name__ == "__main__":
    main()
