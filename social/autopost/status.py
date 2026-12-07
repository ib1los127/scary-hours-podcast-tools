#!/usr/bin/env python3
"""Check a posted item for restrictions the official APIs expose.

  python status.py --platform youtube|tiktok|instagram --id <post id>
  python status.py --from-log [--platform youtube|tiktok|instagram]

YouTube reports uploadStatus, privacyStatus, contentDetails.contentRating.ytRating
(age restriction) and rejection/failure reasons.
TikTok reports Direct Post publish status (and fail_reason). It does not expose
an age-gate or limited-reach field.
Instagram reports media/container status_code and permalink. It does not expose
an age-gate or limited-reach field on organic media.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.log import read_log  # noqa: E402


def _fetch(platform: str, object_id: str) -> dict:
    if platform == "youtube":
        from lib.youtube import fetch_status
        return fetch_status(object_id)
    if platform == "tiktok":
        from lib.tiktok import fetch_status
        return fetch_status(object_id)
    if platform == "instagram":
        from lib.instagram import fetch_status
        return fetch_status(object_id)
    raise SystemExit(f"Unknown platform: {platform}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", choices=("youtube", "tiktok", "instagram"))
    parser.add_argument("--id", help="Video id, TikTok publish_id, or Instagram media/container id.")
    parser.add_argument("--from-log", action="store_true", help="Check entries in posted-log.jsonl.")
    args = parser.parse_args(argv)

    targets: list[tuple[str, str, str]] = []
    if args.from_log:
        rows = read_log()
        if not rows:
            print("posted-log.jsonl is empty or missing. Nothing to check.")
            return 0
        for row in rows:
            platform = row.get("platform")
            post_id = row.get("post_id")
            if not platform or not post_id:
                continue
            if args.platform and platform != args.platform:
                continue
            targets.append((platform, post_id, row.get("clip") or ""))
        if not targets:
            print("No matching log rows.")
            return 0
    else:
        if not args.platform or not args.id:
            parser.error("Provide --platform and --id, or --from-log.")
        targets.append((args.platform, args.id, ""))

    exit_code = 0
    for platform, object_id, clip in targets:
        label = f"{platform} {object_id}" + (f" ({clip})" if clip else "")
        print(f"== {label} ==")
        try:
            result = _fetch(platform, object_id)
        except FileNotFoundError as exc:
            print(exc, file=sys.stderr)
            return 2
        except Exception as exc:  # noqa: BLE001
            print(f"Error: {exc}", file=sys.stderr)
            exit_code = 1
            continue
        print(result.get("summary") or "")
        print(json.dumps({k: v for k, v in result.items() if k != "raw"}, indent=2, ensure_ascii=False, default=str))
        flags = result.get("flags") or {}
        restricted = bool(
            flags.get("age_restricted")
            or flags.get("rejectionReason")
            or flags.get("failureReason")
            or flags.get("uploadStatus") in {"rejected", "failed"}
            or flags.get("status") == "FAILED"
            or flags.get("status_code") in {"ERROR", "EXPIRED"}
        )
        if restricted:
            exit_code = 4
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
