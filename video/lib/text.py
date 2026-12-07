"""Shared text drawing helpers, harvested from video-editor/troll/render.py.

Default typeface is Anton, the house blocky squared-edge font used on stamps,
labels, cards and the endcard. Tracking (`tr`) is the extra gap between letters.
"""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from .paths import FONT_ANTON

GOLD = (255, 200, 48)
WHITE = (255, 255, 255)
RED = (229, 50, 45)
BG = (12, 12, 20)
PLATE = (24, 24, 42)
GREEN = (36, 170, 110)
W, H = 1080, 1920


@lru_cache(maxsize=64)
def font(sz, path=None):
    return ImageFont.truetype(str(path or FONT_ANTON), int(sz))


def tw(s, f, tr=0):
    return sum(f.getlength(c) + tr for c in s) - tr if s else 0


def draw_text(d, xy, s, f, fill, tr=1.5, anchor="l"):
    x, y = xy
    w = tw(s, f, tr)
    if anchor == "m":
        x -= w / 2
    for c in s:
        d.text((x, y), c, font=f, fill=fill)
        x += f.getlength(c) + tr
    return w


def wlen(word, f, tr):
    return sum(tw(t, f, tr) + tr for t, c in word) - tr


def wrap_rich(tokens, f, maxw, tr=1.5):
    lines = [[]]
    cur = 0
    sp = tw(" ", f, tr)
    for word in tokens:
        ww = wlen(word, f, tr)
        if lines[-1] and cur + sp + ww > maxw:
            lines.append([])
            cur = 0
        cur += (sp if lines[-1] else 0) + ww
        lines[-1].append(word)
    return lines


def parse(s, base=WHITE):
    """`[[gold words]]` are drawn in GOLD; everything else in `base`."""
    words, cur, col, buf = [], [], base, ""

    def flush():
        nonlocal buf
        if buf:
            cur.append((buf, col))
            buf = ""

    i = 0
    while i < len(s):
        if s.startswith("[[", i):
            flush()
            col = GOLD
            i += 2
            continue
        if s.startswith("]]", i):
            flush()
            col = base
            i += 2
            continue
        ch = s[i]
        if ch == " ":
            flush()
            if cur:
                words.append(cur)
                cur = []
        else:
            buf += ch
        i += 1
    flush()
    if cur:
        words.append(cur)
    return words


def rich_block(d, cx, y, s, sz, maxw, base=WHITE, lh=1.18, tr=1.5, font_path=None):
    f = font(sz, font_path)
    lines = wrap_rich(parse(s, base), f, maxw, tr)
    sp = tw(" ", f, tr)
    for ln in lines:
        w = sum(wlen(wd, f, tr) for wd in ln) + sp * (len(ln) - 1)
        x = cx - w / 2
        for wd in ln:
            for t_, c in wd:
                x += draw_text(d, (x, y), t_, f, c, tr) + tr
            x += sp - tr
        y += int(sz * lh)
    return y


def rrect(d, box, radius, **kwargs):
    d.rounded_rectangle(box, radius, **kwargs)
