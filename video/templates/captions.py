#!/usr/bin/env python3
"""Speech-caption style from troll/render.py / troll10 caption_layer().

A dark rounded bar, Anton caps, gold on keyword hits, white otherwise, with a
black outline. Trolling v7+ runs uncaptioned, so only use this on clips and
explainers — never burn it onto a trolling cut unless the host asks.
"""
from __future__ import annotations
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image, ImageDraw
from lib.text import font, tw, wlen, wrap_rich, draw_text, GOLD, WHITE, W


DEFAULT_KEYS = {
    "first", "last", "dead", "alive", "firstborn", "plan", "resurrect",
    "adam", "judgment", "alpha", "omega",
}


def caption_layer(words, keywords=None, width=W, box_max=1040, font_size=86):
    """`words` is a list of strings (one caption group). Returns an RGBA strip."""
    keyset = {k.lower() for k in (keywords or DEFAULT_KEYS)}
    im = Image.new("RGBA", (width, 230), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font(font_size)
    toks = [[(w.upper(), GOLD if w.lower().strip(".,") in keyset else WHITE)] for w in words]
    lines = wrap_rich(toks, f, 960, 2)
    sp = tw(" ", f, 2)
    widths = []
    for ln in lines:
        w = sum(wlen(wd, f, 2) for wd in ln) + sp * (len(ln) - 1)
        widths.append(w)
    box_w = min(box_max, max(widths, default=0) + 56)
    box_h = len(lines) * 100 + 28
    x0 = width / 2 - box_w / 2
    d.rounded_rectangle((x0, 8, x0 + box_w, 8 + box_h), 18, fill=(0, 0, 0, 200))
    y = 20
    for ln in lines:
        w = sum(wlen(wd, f, 2) for wd in ln) + sp * (len(ln) - 1)
        x = width / 2 - w / 2
        for wd in ln:
            a, c = wd[0]
            for dx, dy in [(-3, 0), (3, 0), (0, -3), (0, 3)]:
                draw_text(d, (x + dx, y + dy), a, f, (0, 0, 0), 2)
            x += draw_text(d, (x, y), a, f, c, 2) + sp
        y += 100
    return im


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--text", required=True, help="Words in one caption, space-separated.")
    p.add_argument("--keys", default="", help="Comma-separated words to paint gold.")
    p.add_argument("--out", required=True)
    args = p.parse_args()
    keys = [k.strip() for k in args.keys.split(",") if k.strip()] or None
    im = caption_layer(args.text.split(), keywords=keys)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    im.save(args.out)
    print(args.out, im.size)


if __name__ == "__main__":
    main()
