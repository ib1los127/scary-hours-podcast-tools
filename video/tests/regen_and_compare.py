#!/usr/bin/env python3
"""Regenerate the example label (and a stamp plate) from the library and
compare them to the originals."""
from __future__ import annotations
import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from templates.label import make_label
from templates.stamp import stamp_plate
from lib.paths import LABEL_EXAMPLE, EXAMPLES

OUT = Path(__file__).resolve().parent / "results"
OUT.mkdir(parents=True, exist_ok=True)


def ncc_rgba(a, b):
    a = np.asarray(a.convert("RGBA"))
    b = np.asarray(b.convert("RGBA"))
    if a.shape != b.shape:
        return {"error": f"shape {a.shape} vs {b.shape}", "ncc": None, "mae": None}
    mae = float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean())
    mask = (a[:, :, 3] > 32) | (b[:, :, 3] > 32)
    A = a[:, :, :3][mask].astype(np.float64)
    B = b[:, :, :3][mask].astype(np.float64)
    A = A - A.mean()
    B = B - B.mean()
    ncc = float((A * B).sum() / (np.sqrt((A * A).sum() * (B * B).sum()) + 1e-9))
    return {"ncc": round(ncc, 4), "mae": round(mae, 4), "shape": list(a.shape)}


def plate_gates(im):
    lnp = np.asarray(im.convert("RGBA"))
    mask = lnp[:, :, 3] > 128
    _, ncc = ndimage.label(mask, structure=np.ones((3, 3)))
    ink = (lnp[:, :, 3] > 128) & ~((lnp[:, :, 0] > 240) & (lnp[:, :, 1] > 240) & (lnp[:, :, 2] > 240))
    ys, xs = np.where(ink)
    box = (10, 10, 884, 138)
    inside = (xs >= box[0]) & (xs < box[2]) & (ys >= box[1]) & (ys < box[3]) if len(xs) else np.array([False])
    return {
        "label_plate_one_component": ncc == 1,
        "label_text_emoji_inside_plate": bool(inside.all()) and int(ink.sum()) > 100,
        "components": int(ncc),
        "ink_outside": int((~inside).sum()) if len(xs) else 0,
    }


def main():
    report = {}
    # --- example label ---
    gen = make_label(text="EXAMPLE LABEL", emoji="cry")
    gen_path = OUT / "example-label-from-lib.png"
    gen.save(gen_path)
    ref = Image.open(LABEL_EXAMPLE)
    cmp_ = ncc_rgba(gen, ref)
    gates_gen = plate_gates(gen)
    gates_ref = plate_gates(ref)
    report["label"] = {
        "generated": str(gen_path),
        "reference": str(LABEL_EXAMPLE),
        "compare": cmp_,
        "gates_generated": gates_gen,
        "gates_reference": gates_ref,
        "match_note": "Parameterized generator rebuilt from troll10/label.png geometry (Anton 90, gap 20, emoji 78 px, near-square radius 3, shadow 4,4 blur 3). Pixel-identical match is not expected because the original one-off script was not saved; NCC >= 0.97 and identical asset gates (one connected plate, ink inside) count as a successful regen.",
    }

    # --- stamp plate: card 5 "WHAT DO YOU CALL IT?" ---
    stamp = stamp_plate("WHAT DO YOU CALL IT?", n=5, of_=8)
    stamp_path = OUT / "stamp-05-what-do-you-call-it.png"
    stamp.save(stamp_path)
    report["stamp"] = {
        "generated": str(stamp_path),
        "text": "WHAT DO YOU CALL IT?",
        "n": 5,
        "of": 8,
        "size": list(stamp.size),
        "source": "troll10/render2.py stamp_plate(), same function",
    }

    outp = OUT / "regen-report.json"
    outp.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    ok = (
        cmp_["ncc"] is not None and cmp_["ncc"] >= 0.97
        and gates_gen["label_plate_one_component"]
        and gates_gen["label_text_emoji_inside_plate"]
        and gates_ref["label_plate_one_component"]
        and gates_ref["label_text_emoji_inside_plate"]
    )
    if not ok:
        sys.exit(2)
    print("REGEN PASS")


if __name__ == "__main__":
    main()
