#!/usr/bin/env python3
"""Statement stamp plate, harvested from troll10/render2.py stamp_plate().

A slightly rotated off-white card with a black 'STATEMENT N OF M' tab and
Anton body text. Lands on the lower half of a freeze, 0.30 s after the vine
or alert (with a short scale pop). Stay below y=1100 so the plate never
covers a face or a live caption in the upper tile.

Example:
  python3 video/templates/stamp.py \\
      --text "WHAT DO YOU CALL IT?" --n 5 --of 8 --out /tmp/stamp.png
"""
from __future__ import annotations
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image, ImageDraw
from lib.text import font, tw, wlen, wrap_rich, parse, draw_text, WHITE


def stamp_plate(text, n=1, of_=8, rotate=3, tab_prefix="STATEMENT",
                max_width=840, width=940, size_range=(100, 50, -4),
                fill=(245, 245, 245, 255), outline=(0, 0, 0, 255),
                outline_w=10, tab_fill=(0, 0, 0, 255)):
    """Return an RGBA stamp (rotated if rotate != 0). `n`/`of_` number the tab."""
    for sz in range(*size_range):
        f = font(sz)
        lines = wrap_rich(parse(text, base=(0, 0, 0)), f, max_width, 2)
        line_h = int(sz * 1.12)
        widest = max(
            (sum(wlen(wd, f, 2) for wd in ln) + tw(" ", f, 2) * (len(ln) - 1)
             for ln in lines),
            default=0,
        )
        if len(lines) * line_h <= 430 and widest <= max_width:
            break
    hh = len(lines) * int(sz * 1.12) + 120
    im = Image.new("RGBA", (width, hh + 70), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 60, width - 1, hh + 59), fill=fill, outline=outline, width=outline_w)
    tab = f"{tab_prefix} {n} OF {of_}"
    d.rectangle((24, 0, 24 + 420, 66), fill=tab_fill)
    draw_text(d, (44, 8), tab, font(44), WHITE, 3)
    y = 95
    for ln in lines:
        sp = tw(" ", f, 2)
        w = sum(wlen(wd, f, 2) for wd in ln) + sp * (len(ln) - 1)
        x = width / 2 - w / 2
        for wd in ln:
            for t_, c in wd:
                x += draw_text(d, (x, y), t_, f, (0, 0, 0), 2) + 2
            x += sp - 2
        y += int(sz * 1.12)
    if rotate:
        im = im.rotate(rotate, expand=True, resample=Image.BICUBIC)
    return im


def main():
    p = argparse.ArgumentParser(description="Render a statement stamp plate.")
    p.add_argument("--text", required=True)
    p.add_argument("--n", type=int, default=1)
    p.add_argument("--of", dest="of_", type=int, default=8)
    p.add_argument("--rotate", type=float, default=3)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    im = stamp_plate(args.text, n=args.n, of_=args.of_, rotate=args.rotate)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    im.save(args.out)
    print(args.out, im.size)


if __name__ == "__main__":
    main()
