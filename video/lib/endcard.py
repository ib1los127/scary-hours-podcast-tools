"""House outro / endcard, harvested from video-editor/troll/render.py endcard().

Dark plate, pulsing logo, 'ALL THE ARGUMENTS AND SOURCES AT', gold
SCARYHOURSPODCAST.COM with an underline wipe, and 'FULL EPISODE @SCARYHOURSPODCAST'.
The label stays off this card (troll-alpha-omega v10). Play the house-outro VO
under it (intros-outros/house-outro-vo.wav).
"""
from __future__ import annotations
import argparse
import math
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image, ImageDraw
from lib.paths import LOGO, INTROS_OUTROS
from lib.text import W, H, BG, GOLD, WHITE, font, draw_text, rich_block, tw


def endcard(t=0.8, url="SCARYHOURSPODCAST.COM",
            kicker="ALL THE ARGUMENTS AND SOURCES AT",
            handle="FULL EPISODE  @SCARYHOURSPODCAST",
            size=(W, H)):
    w, h = size
    im = Image.new("RGBA", (w, h), BG + (255,))
    d = ImageDraw.Draw(im)
    logo = Image.open(LOGO).convert("RGBA")
    pulse = 1 + 0.035 * math.sin(t * 2 * math.pi / 1.6)
    lw = int(820 * pulse)
    lg = logo.resize((lw, int(lw * logo.size[1] / logo.size[0])), Image.LANCZOS)
    im.alpha_composite(lg, ((w - lw) // 2, 380))
    rich_block(d, w // 2, 960, kicker, 62, 960, lh=1.1, tr=2)
    ug = min(1, t / 0.6)
    draw_text(d, (w // 2, 1070), url, font(86), GOLD, 2, "m")
    uw = tw(url, font(86), 2)
    d.rectangle((w // 2 - uw / 2, 1185, w // 2 - uw / 2 + uw * ug, 1195), fill=GOLD)
    draw_text(d, (w // 2, 1300), handle, font(56), WHITE, 3, "m")
    return im


def main():
    p = argparse.ArgumentParser(description="Render one house-outro still.")
    p.add_argument("--t", type=float, default=0.8, help="Time into the outro, in seconds (underline wipe finishes at 0.6).")
    p.add_argument("--out", default=str(INTROS_OUTROS / "house-outro-still.png"))
    p.add_argument("--url", default="SCARYHOURSPODCAST.COM")
    p.add_argument("--handle", default="FULL EPISODE  @SCARYHOURSPODCAST")
    args = p.parse_args()
    im = endcard(t=args.t, url=args.url, handle=args.handle)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    im.save(args.out)
    print(args.out, im.size)


if __name__ == "__main__":
    main()
