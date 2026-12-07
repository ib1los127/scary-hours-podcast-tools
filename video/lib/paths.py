"""Canonical paths inside the shared video-assets library."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "fonts"
SFX = ROOT / "sfx"
BRAND = ROOT / "brand"
TEMPLATES = ROOT / "templates"
INTROS_OUTROS = ROOT / "intros-outros"
VOICE = ROOT / "voice"
GATES = ROOT / "gates"
EMOJI = TEMPLATES / "emoji"
EXAMPLES = TEMPLATES / "examples"

FONT_ANTON = FONTS / "Anton-Regular.ttf"
FONT_LUCKIEST = FONTS / "LuckiestGuy-Regular.ttf"
FONT_BEBAS = FONTS / "BebasNeue-Regular.ttf"
FONT_OSWALD = FONTS / "Oswald-Variable.ttf"
FONT_INTER = FONTS / "Inter-Variable.ttf"
FONT_GARAMOND = FONTS / "EBGaramond-Variable.ttf"
FONT_GARAMOND_I = FONTS / "EBGaramond-Italic-Variable.ttf"
FONT_ATKINSON = FONTS / "AtkinsonHyperlegible-Regular.ttf"
FONT_ATKINSON_BOLD = FONTS / "AtkinsonHyperlegible-Bold.ttf"
FONT_BARLOW = FONTS / "BarlowCondensed-Regular.ttf"
FONT_BARLOW_BOLD = FONTS / "BarlowCondensed-Bold.ttf"
FONT_BARLOW_BLACK = FONTS / "BarlowCondensed-Black.ttf"

LOGO = BRAND / "scary-hours-logo.png"
LOGO_BLACK = BRAND / "scary-hours-logo-black.png"

HOUSE_OUTRO_VO = INTROS_OUTROS / "house-outro-vo.wav"
HOUSE_OUTRO_WORDS = INTROS_OUTROS / "house-outro-vo.words.json"

CRY_EMOJI = EMOJI / "cry.png"
LABEL_EXAMPLE = EXAMPLES / "example-label.png"
