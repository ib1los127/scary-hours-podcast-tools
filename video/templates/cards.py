#!/usr/bin/env python3
"""Lower-third and exhibit card layouts, harvested from troll/render.py.

Parameterized: pass the label, citation, quote (use [[gold]] for highlights)
and optional note. card_live is the 'LIVE / THE LIVE TITLE / STATEMENT N OF M'
plate used under her tile on early trolling cuts.
"""
from __future__ import annotations
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image, ImageDraw
from lib.text import (
    W, H, GOLD, WHITE, RED, BG, PLATE, font, draw_text, rich_block, rrect,
)


def card_verse(label, cite, quote, note=None, note_color=RED, y0=1080,
               size=(W, H)):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rrect(d, (50, y0, size[0] - 50, size[1] - 80), 30, fill=PLATE + (255,),
          outline=(255, 255, 255, 120), width=4)
    # gold tag
    f = font(38)
    tw_ = sum(f.getlength(c) + 0 for c in label)
    tag_w = tw_ + 44
    rrect(d, (90, y0 + 40, 90 + tag_w, y0 + 40 + 38 + 22), 10, fill=GOLD + (255,))
    draw_text(d, (90 + 22, y0 + 48), label, f, BG, 2)
    draw_text(d, (90, y0 + 150), cite, font(84), GOLD, 3)
    rich_block(d, size[0] // 2, y0 + 280, quote, 66, 880, lh=1.12)
    if note:
        rich_block(d, size[0] // 2, y0 + 520, note, 44, 880, base=note_color, lh=1.1)
    return im


def card_live(n=1, of_=8, title="", y0=1240, size=(W, H)):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rrect(d, (50, y0, size[0] - 50, 1800), 30, fill=PLATE + (255,),
          outline=(255, 255, 255, 120), width=4)
    rrect(d, (90, y0 + 35, 300, y0 + 105), 12, fill=RED + (255,))
    d.ellipse((108, y0 + 58, 132, y0 + 82), fill=WHITE + (255,))
    draw_text(d, (145, y0 + 45), "LIVE", font(52), WHITE, 3)
    draw_text(d, (330, y0 + 55), "THE LIVE TITLE:", font(40), (200, 200, 215), 3)
    if title:
        rich_block(d, size[0] // 2, y0 + 130, f"“{title}”", 66, 880, lh=1.12)
    rrect(d, (90, y0 + 400, size[0] - 90, y0 + 520), 14, fill=GOLD + (255,))
    rich_block(d, size[0] // 2, y0 + 425, f"HER STATEMENT {n} OF {of_}", 56, 860,
               base=BG, lh=1.0, tr=2)
    return im


def card_big(text, y0=1100, size=(W, H)):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rrect(d, (50, y0, size[0] - 50, size[1] - 80), 30, fill=PLATE + (255,),
          outline=GOLD + (255,), width=6)
    rich_block(d, size[0] // 2, y0 + 60, text, 70, 920, lh=1.12, tr=2)
    return im


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--kind", choices=["verse", "live", "big"], default="verse")
    p.add_argument("--label", default="EXHIBIT A")
    p.add_argument("--cite", default="QURAN 57:3")
    p.add_argument("--quote", default="He is [[the First and the Last]]")
    p.add_argument("--note", default="")
    p.add_argument("--title", default="")
    p.add_argument("--n", type=int, default=1)
    p.add_argument("--of", dest="of_", type=int, default=8)
    p.add_argument("--text", default="")
    p.add_argument("--out", required=True)
    args = p.parse_args()
    if args.kind == "verse":
        im = card_verse(args.label, args.cite, args.quote, args.note or None)
    elif args.kind == "live":
        im = card_live(n=args.n, of_=args.of_, title=args.title)
    else:
        im = card_big(args.text or args.quote)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    im.save(args.out)
    print(args.out, im.size)


if __name__ == "__main__":
    main()
