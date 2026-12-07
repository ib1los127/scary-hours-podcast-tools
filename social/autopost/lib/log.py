"""Append and read the post log (JSONL, timestamps in ET)."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from .paths import ET, ET_LABEL, LOG_PATH


def now_et() -> datetime:
    return datetime.now(ET)


def format_et(when: datetime | None = None) -> str:
    stamp = when or now_et()
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=ET)
    else:
        stamp = stamp.astimezone(ET)
    clock = stamp.strftime("%Y-%m-%d %I:%M %p")
    clock = clock.replace(" 0", " ")
    if clock.startswith("0"):
        clock = clock[1:]
    return f"{clock} {ET_LABEL}"


def iso_et(when: datetime | None = None) -> str:
    stamp = when or now_et()
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=ET)
    else:
        stamp = stamp.astimezone(ET)
    return stamp.isoformat(timespec="seconds")


def clip_label(video_path: str | None, meta_clip: str | None = None) -> str:
    if meta_clip:
        return meta_clip
    if video_path:
        return video_path.rsplit("/", 1)[-1]
    return ""


def append_post(
    *,
    platform: str,
    clip: str,
    post_id: str,
    url: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    when = now_et()
    record: dict[str, Any] = {
        "platform": platform,
        "clip": clip,
        "post_id": post_id,
        "url": url,
        "timestamp": iso_et(when),
        "timestamp_et": f"{iso_et(when)} ({ET_LABEL})",
    }
    if extra:
        # Never allow a personal-name field to be smuggled in.
        safe = {k: v for k, v in extra.items() if k.lower() not in {"name", "legal_name", "full_name"}}
        record.update(safe)
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def read_log() -> list[dict[str, Any]]:
    if not LOG_PATH.is_file():
        return []
    rows: list[dict[str, Any]] = []
    with LOG_PATH.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows
