#!/usr/bin/env python3
"""Unified house-style label: one connected white plate, all-caps Anton, optional emoji.

Harvested from the troll-alpha-omega v9/v10 label (host 3:35–3:57 PM ET Dec 3).
The whole title and emoji sit on a single slightly-rounded white plate with a
soft drop shadow — never as separate floating pieces.

Example:
  python3 video/templates/label.py \\
      --text "EXAMPLE LABEL" --emoji cry \\
      --out /tmp/label.png

Defaults match the approved v10 plate (894x148, vertical center on the
black/panel boundary at y=339 when composited on a 1080x1920 frame).
"""
from __future__ import annotations
import argparse
import sys
from pathlib import Path

# Allow running as a script without installing the package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from lib.paths import FONT_ANTON, CRY_EMOJI, EXAMPLES, EMOJI
from lib.text import font as anton_font, tw

# Geometry recovered from troll10/label.png (894x148).
DEFAULTS = dict(
    canvas=(894, 148),
    pad=10,
    plate_w=874,
    plate_h=128,
    radius=3,          # near-square corners, as the host asked
    font_size=90,
    tracking=0,
    gap=20,
    emoji_h=78,
    shadow_off=(4, 4),
    shadow_blur=3,
    shadow_alpha=80,
    text="EXAMPLE LABEL",
)


def _emoji_image(emoji):
    if emoji is None:
        return None
    p = Path(emoji)
    if not p.exists():
        cand = EMOJI / f"{emoji}.png"
        if cand.exists():
            p = cand
        else:
            return emoji  # treat as a character and hope the font can draw it
    return Image.open(p).convert("RGBA")


def make_label(text=None, emoji="cry", font_size=None, tracking=None,
               canvas=None, pad=None, plate_w=None, plate_h=None, radius=None,
               gap=None, emoji_h=None, shadow_off=None, shadow_blur=None,
               shadow_alpha=None, font_path=None, all_caps=True,
               fill=(0, 0, 0, 255), plate=(255, 255, 255, 255),
               text_dy=0, emoji_dy=0, emoji_dx=-3):
    """Return an RGBA image of one connected label plate.

    Parameters are the knob set: text, position is decided by the caller when
    compositing (see place_on_frame). Size follows canvas/plate_* or shrinks
    to fit if text is longer than the default.
    """
    text = (text if text is not None else DEFAULTS["text"])
    if all_caps:
        text = text.upper()
    canvas = canvas or DEFAULTS["canvas"]
    pad = DEFAULTS["pad"] if pad is None else pad
    plate_w = DEFAULTS["plate_w"] if plate_w is None else plate_w
    plate_h = DEFAULTS["plate_h"] if plate_h is None else plate_h
    radius = DEFAULTS["radius"] if radius is None else radius
    font_size = DEFAULTS["font_size"] if font_size is None else font_size
    tracking = DEFAULTS["tracking"] if tracking is None else tracking
    gap = DEFAULTS["gap"] if gap is None else gap
    emoji_h = DEFAULTS["emoji_h"] if emoji_h is None else emoji_h
    shadow_off = shadow_off or DEFAULTS["shadow_off"]
    shadow_blur = DEFAULTS["shadow_blur"] if shadow_blur is None else shadow_blur
    shadow_alpha = DEFAULTS["shadow_alpha"] if shadow_alpha is None else shadow_alpha
    font_path = font_path or FONT_ANTON

    # Auto-widen the plate if the title is longer than the v10 default.
    f = ImageFont.truetype(str(font_path), int(font_size))
    imt = Image.new("L", (2400, 300), 0)
    dt = ImageDraw.Draw(imt)
    x = 0
    for c in text:
        dt.text((x, 0), c, font=f, fill=255)
        x += f.getlength(c) + tracking
    bb = imt.getbbox() or (0, 0, 0, 0)
    tw_, th = bb[2] - bb[0], bb[3] - bb[1]

    em = None
    if emoji:
        em = _emoji_image(emoji)
        if isinstance(em, Image.Image):
            ew = int(round(em.size[0] * emoji_h / em.size[1]))
            em = em.resize((ew, emoji_h), Image.Resampling.LANCZOS)
            em_w = em.size[0]
        else:
            # Draw the character with Anton; color emoji won't work, so skip if it's a codepoint we can't draw well.
            em = None
            em_w = 0
    else:
        em_w = 0

    content_w = tw_ + ((gap + em_w) if em_w else 0)
    need_w = content_w + 48
    if need_w > plate_w:
        extra = need_w - plate_w
        plate_w = need_w
        cw, ch = canvas
        canvas = (cw + extra, ch)

    W, H = canvas
    box = (pad, pad, pad + plate_w - 1, pad + plate_h - 1)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(box, radius=radius, fill=(0, 0, 0, shadow_alpha))
    if shadow_blur:
        sh = sh.filter(ImageFilter.GaussianBlur(shadow_blur))
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.alpha_composite(sh, shadow_off)
    d = ImageDraw.Draw(out)
    d.rounded_rectangle(box, radius=radius, fill=plate)

    content_x = pad + (plate_w - content_w) // 2
    content_y = pad + (plate_h - max(th, emoji_h if em is not None else th)) // 2 + text_dy
    cx = content_x - bb[0]
    cy = content_y - bb[1]
    for c in text:
        d.text((cx, cy), c, font=f, fill=fill)
        cx += f.getlength(c) + tracking
    if em is not None:
        ey = pad + (plate_h - em.size[1]) // 2 + emoji_dy
        ex = content_x + tw_ + gap + emoji_dx
        out.alpha_composite(em, (int(ex), int(ey)))
    return out


def place_on_frame(label, frame_size=(1080, 1920), mode="boundary",
                   boundary_y=339, top_y=16, xy=None):
    """Return (x, y) for compositing.

    mode:
      - 'boundary': vertical center sits on boundary_y (v10, host 3:57 PM ET)
      - 'top': near the top edge (v9)
      - 'center': exact frame center (v8; may cover faces and stamps)
      - 'xy': use xy= as given
    """
    W, H = frame_size
    lw, lh = label.size
    if xy is not None:
        return tuple(xy)
    x = (W - lw) // 2
    if mode == "top":
        return x, int(top_y)
    if mode == "center":
        return x, (H - lh) // 2
    # boundary (default)
    return x, int(boundary_y - lh // 2)


def main():
    p = argparse.ArgumentParser(description="Render a unified house-style label plate.")
    p.add_argument("--text", default=DEFAULTS["text"])
    p.add_argument("--emoji", default="cry", help="templates/emoji/<name>.png, a PNG path, or 'none'")
    p.add_argument("--font-size", type=int, default=DEFAULTS["font_size"])
    p.add_argument("--tracking", type=float, default=DEFAULTS["tracking"])
    p.add_argument("--gap", type=int, default=DEFAULTS["gap"])
    p.add_argument("--radius", type=int, default=DEFAULTS["radius"])
    p.add_argument("--out", required=True)
    args = p.parse_args()
    emoji = None if args.emoji in ("none", "", "off") else args.emoji
    im = make_label(text=args.text, emoji=emoji, font_size=args.font_size,
                    tracking=args.tracking, gap=args.gap, radius=args.radius)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    im.save(args.out)
    print(args.out, im.size)


if __name__ == "__main__":
    main()
