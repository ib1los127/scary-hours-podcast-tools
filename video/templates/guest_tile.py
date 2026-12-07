#!/usr/bin/env python3
"""Host/guest name chips and tiles, harvested from troll/render.py.

The small 'THE LIVE HOST' chip sits on the footage (v1–v6; later trolling
cuts dropped it when the top label arrived). guest_tile is a name + subtitle
plate for two-person layouts (the desks / doors cards).
"""
from __future__ import annotations
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image, ImageDraw
from lib.text import font, tw, draw_text, rrect, WHITE, BG, GOLD


def host_chip(text="THE LIVE HOST", font_size=38, fill=(0, 0, 0, 200)):
    f = font(font_size)
    cw = int(tw(text, f, 3)) + 40
    im = Image.new("RGBA", (cw, 56), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rrect(d, (0, 0, cw, 56), 10, fill=fill)
    draw_text(d, (20, 8), text, f, WHITE, 3)
    return im


def guest_tile(name, subtitle="", width=420, height=280, fill=GOLD + (255,),
               name_size=62, sub_size=31):
    im = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rrect(d, (0, 0, width - 1, height - 1), 24, fill=fill)
    draw_text(d, (width / 2, 80), name.upper(), font(name_size), BG, 2, "m")
    if subtitle:
        draw_text(d, (width / 2, 160), subtitle, font(sub_size), BG, 1, "m")
    return im


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--kind", choices=["chip", "tile"], default="chip")
    p.add_argument("--name", default="THE LIVE HOST")
    p.add_argument("--subtitle", default="")
    p.add_argument("--out", required=True)
    args = p.parse_args()
    im = host_chip(args.name) if args.kind == "chip" else guest_tile(args.name, args.subtitle)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    im.save(args.out)
    print(args.out, im.size)


if __name__ == "__main__":
    main()
