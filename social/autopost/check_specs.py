#!/usr/bin/env python3
"""Check one or more videos against official YouTube, TikTok and Instagram specs.

  python check_specs.py ./clips/01-gog-magog-stones-v5.mp4
  python check_specs.py --all
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.paths import CLIPS_DIR  # noqa: E402
from lib.specs import check_video, format_probe  # noqa: E402

DEFAULT_CLIPS = [
    CLIPS_DIR / "01-gog-magog-stones-v5.mp4",
    CLIPS_DIR / "02-preservation-memory-v2.mp4",
    CLIPS_DIR / "03-jihad-defensive-only-v3.mp4",
    CLIPS_DIR / "04-ibn-taymiyya-v2.mp4",
    CLIPS_DIR / "05-womens-rights-compilation.mp4",
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("videos", nargs="*", type=Path)
    parser.add_argument("--all", action="store_true", help="Check the five Nov 29 approved clips.")
    parser.add_argument("--platform", choices=("youtube", "tiktok", "instagram"), action="append")
    args = parser.parse_args(argv)
    videos = list(args.videos)
    if args.all or not videos:
        videos = list(DEFAULT_CLIPS)
    platforms = args.platform or ["youtube", "tiktok", "instagram"]
    exit_code = 0
    for video in videos:
        print(f"== {video} ==")
        result = check_video(video, platforms=platforms)
        print(" ", format_probe(result["probe"]))
        if not result["issues"]:
            print("  OK on", ", ".join(platforms))
        for issue in result["issues"]:
            print(f"  [{issue.level.upper()}] {issue.platform}: {issue.message}")
            if issue.level == "fail":
                exit_code = 3
        print()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
