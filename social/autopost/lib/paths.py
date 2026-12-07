"""Locations for the self-hosted poster.

Override pack and clip folders with AUTOPOST_META_DIR and AUTOPOST_CLIPS_DIR.
Secrets stay in this package's secrets/ folder (gitignored) or in environment variables.
"""

from __future__ import annotations

import os
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SECRETS_DIR = ROOT / "secrets"
LOG_PATH = ROOT / "posted-log.jsonl"
FIXTURES_DIR = ROOT / "fixtures"
META_DIR = Path(os.environ.get("AUTOPOST_META_DIR", str(ROOT / "packs")))
CLIPS_DIR = Path(os.environ.get("AUTOPOST_CLIPS_DIR", str(ROOT / "clips")))

# All timestamps shown in the log use this zone.
ET = ZoneInfo("America/New_York")
ET_LABEL = "ET"

# Graph API version used in official Instagram examples as of Nov 2026.
GRAPH_API_VERSION = "v27.0"
