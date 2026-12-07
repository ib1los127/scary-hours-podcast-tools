#!/usr/bin/env python3
"""Post a short vertical clip to YouTube, TikTok or Instagram.

  python post.py --platform youtube|tiktok|instagram --video <path> --meta <clip md> [--dry-run] [--force]

Refuses to post (or dry-run) a pack file whose status is not APPROVED, unless --force is passed.
X is handled by a separate connector and is not implemented here.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow `python post.py` from this folder without installing a package.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.log import append_post, clip_label, format_et, now_et  # noqa: E402
from lib.meta import check_text_limits, compose_text, load_clip_meta, require_approved  # noqa: E402
from lib.paths import CLIPS_DIR  # noqa: E402
from lib.specs import check_video, format_probe  # noqa: E402


PLATFORMS = ("youtube", "tiktok", "instagram")


def _resolve_video(args_video: str | None, meta_video: str) -> Path:
    candidates: list[Path] = []
    if args_video:
        candidates.append(Path(args_video))
    if meta_video:
        named = Path(meta_video)
        candidates.append(named)
        if not named.is_absolute():
            candidates.append(CLIPS_DIR / named.name)
    for path in candidates:
        if path.is_file():
            return path
    tried = ", ".join(str(p) for p in candidates) or "(none)"
    raise SystemExit(f"Video file not found. Looked at: {tried}")


def _plan(platform: str, video: Path, meta, public_url: str | None) -> dict:
    if platform == "youtube":
        from lib.youtube import planned_request
        return planned_request(video, meta)
    if platform == "tiktok":
        from lib.tiktok import planned_request
        return planned_request(video, meta)
    if platform == "instagram":
        from lib.instagram import planned_request
        return planned_request(video, meta, public_url=public_url)
    raise SystemExit(f"Unknown platform: {platform}")


def _post(platform: str, video: Path, meta, public_url: str | None) -> dict:
    if platform == "youtube":
        from lib.youtube import post_video
        return post_video(video, meta)
    if platform == "tiktok":
        from lib.tiktok import post_video
        return post_video(video, meta)
    if platform == "instagram":
        from lib.instagram import post_video
        return post_video(video, meta, public_url=public_url)
    raise SystemExit(f"Unknown platform: {platform}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", required=True, choices=PLATFORMS)
    parser.add_argument("--video", help="Path to the video file (mp4). Overrides the filename in the meta file.")
    parser.add_argument("--meta", required=True, help="Path to the X Viral clip markdown file.")
    parser.add_argument("--dry-run", action="store_true", help="Parse, check specs and print the planned request. Do not upload or write the log.")
    parser.add_argument("--force", action="store_true", help="Allow posting a file whose status is not APPROVED.")
    parser.add_argument(
        "--public-url",
        help="Instagram only: publicly reachable video URL (uses video_url instead of rupload).",
    )
    args = parser.parse_args(argv)

    meta = load_clip_meta(args.meta)
    try:
        require_approved(meta, force=args.force)
    except SystemExit as exc:
        print(exc, file=sys.stderr)
        return 2

    video = _resolve_video(args.video, meta.video)
    payload = compose_text(getattr(meta, args.platform if args.platform != "instagram" else "instagram"), args.platform)
    text_problems = check_text_limits(args.platform, payload)
    spec = check_video(video, platforms=[args.platform])
    probe = spec["probe"]

    print(f"Meta:    {meta.path}")
    print(f"Status:  {meta.status or '(missing)'}  approved={meta.approved}  force={args.force}")
    print(f"Video:   {video}")
    print(f"Probe:   {format_probe(probe)}")
    if spec["issues"]:
        for issue in spec["issues"]:
            print(f"  [{issue.level.upper()}] {issue.platform}: {issue.message}")
    else:
        print("  Specs: no issues.")
    if text_problems:
        for problem in text_problems:
            print(f"  [FAIL] text: {problem}")

    hard_fails = [i.message for i in spec["issues"] if i.level == "fail"] + text_problems
    plan = _plan(args.platform, video, meta, args.public_url)
    print("Planned request:")
    print(json.dumps(plan, indent=2, ensure_ascii=False, default=str))

    if args.dry_run:
        if hard_fails:
            print("Dry-run: would refuse to upload because of the FAIL items above.", file=sys.stderr)
            return 3
        print(f"Dry-run complete at {format_et(now_et())}. Nothing was uploaded and the log was not written.")
        return 0

    if hard_fails and not args.force:
        print("Refusing to upload because of the FAIL items above. Pass --force to override.", file=sys.stderr)
        return 3

    result = _post(args.platform, video, meta, args.public_url)
    record = append_post(
        platform=args.platform,
        clip=clip_label(str(video), Path(meta.video).name if meta.video else video.name),
        post_id=str(result.get("post_id") or ""),
        url=str(result.get("url") or ""),
        extra={"status": meta.status} if meta.status else None,
    )
    print("Posted:")
    print(json.dumps(record, indent=2, ensure_ascii=False))
    if result.get("notes"):
        for note in result["notes"]:
            print(f"Note: {note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
