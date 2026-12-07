"""Parse X Viral copy-pack markdown files.

Expected location: $AUTOPOST_META_DIR/clip-0N-*.md (defaults to packs/ next to this tool)

The pack was described as one file per clip, with sections in this order:
  X (main post, sources reply)
  YouTube Shorts (title, description, hashtags, pinned comment)
  TikTok (caption, hashtags, cover text, first comment)
  Instagram Reels (caption, hashtags, cover text, first comment)
Each file names its video file and a status line: DRAFT, or APPROVED plus a date.

No pack files existed in that folder when this parser was written, so it
accepts a wide range of heading levels, bold labels, and key: value lines.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


SECTION_ALIASES = {
    "x": "x",
    "twitter": "x",
    "x post": "x",
    "youtube": "youtube",
    "youtube shorts": "youtube",
    "youtube short": "youtube",
    "shorts": "youtube",
    "yt": "youtube",
    "tiktok": "tiktok",
    "tt": "tiktok",
    "instagram": "instagram",
    "instagram reels": "instagram",
    "instagram reel": "instagram",
    "ig": "instagram",
    "ig reels": "instagram",
    "reels": "instagram",
}

FIELD_ALIASES = {
    "title": "title",
    "description": "description",
    "desc": "description",
    "hashtags": "hashtags",
    "hash tags": "hashtags",
    "tags": "hashtags",
    "pinned comment": "pinned_comment",
    "pinned comments": "pinned_comment",
    "pin comment": "pinned_comment",
    "caption": "caption",
    "cover text": "cover_text",
    "cover": "cover_text",
    "first comment": "first_comment",
    "opening comment": "first_comment",
    "main post": "main_post",
    "post": "main_post",
    "hook": "main_post",
    "sources reply": "sources_reply",
    "source reply": "sources_reply",
    "sources": "sources_reply",
    "video": "video",
    "video file": "video",
    "clip": "video",
    "file": "video",
    "status": "status",
}

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
BOLD_LABEL_RE = re.compile(r"^\*\*(.+?)\*\*\s*:?\s*(.*)$")
PLAIN_LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 /_-]{0,40})\s*:\s*(.*)$")
STATUS_LINE_RE = re.compile(
    r"(?i)\bstatus\b\s*[:=]\s*(.+)$"
)
APPROVED_RE = re.compile(r"(?i)\bAPPROVED\b")
DRAFT_RE = re.compile(r"(?i)\bDRAFTS?\b")
VIDEO_NAME_RE = re.compile(
    r"""(?ix)
    (?:video\s*file|video|clip\s*file|clip)\s*[:=]\s*
    [`'\"]?([^\s`'\"]+\.(?:mp4|mov|webm|m4v))[`'\"]?
    """
)
BARE_VIDEO_RE = re.compile(r"""(?ix)(?<!\w)([0-9a-z][\w.-]*\.(?:mp4|mov|webm|m4v))(?!\w)""")
FENCE_RE = re.compile(r"^```.*$")


def _norm(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[#*_`]+", "", text)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[:.\-—–]+$", "", text).strip()
    return text


def _strip_heading(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^\d+[\.)]\s+", "", text)
    text = re.sub(r"^[^A-Za-z0-9]+", "", text)
    # Drop trailing parentheticals like "(draft)"
    return text.strip()


def _clean_body(text: str) -> str:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out: list[str] = []
    in_fence = False
    for line in lines:
        if FENCE_RE.match(line.strip()):
            in_fence = not in_fence
            continue
        out.append(line)
    body = "\n".join(out).strip()
    body = re.sub(r"\n{3,}", "\n\n", body)
    return body


def _split_hashtags(text: str) -> list[str]:
    if not text:
        return []
    tokens: list[str] = []
    for raw in re.split(r"[\s,]+", text.strip()):
        token = raw.strip().lstrip("#")
        token = re.sub(r"[^\w]+$", "", token, flags=re.UNICODE)
        if token:
            tokens.append("#" + token)
    # Preserve order, drop duplicates.
    seen: set[str] = set()
    unique: list[str] = []
    for tag in tokens:
        key = tag.lower()
        if key not in seen:
            seen.add(key)
            unique.append(tag)
    return unique


def _looks_like_status(value: str) -> bool:
    return bool(APPROVED_RE.search(value) or DRAFT_RE.search(value))


@dataclass
class PlatformCopy:
    title: str = ""
    description: str = ""
    caption: str = ""
    hashtags: list[str] = field(default_factory=list)
    pinned_comment: str = ""
    cover_text: str = ""
    first_comment: str = ""
    main_post: str = ""
    sources_reply: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "description": self.description,
            "caption": self.caption,
            "hashtags": list(self.hashtags),
            "pinned_comment": self.pinned_comment,
            "cover_text": self.cover_text,
            "first_comment": self.first_comment,
            "main_post": self.main_post,
            "sources_reply": self.sources_reply,
        }


@dataclass
class ClipMeta:
    path: Path
    status: str = ""
    approved: bool = False
    video: str = ""
    title_line: str = ""
    x: PlatformCopy = field(default_factory=PlatformCopy)
    youtube: PlatformCopy = field(default_factory=PlatformCopy)
    tiktok: PlatformCopy = field(default_factory=PlatformCopy)
    instagram: PlatformCopy = field(default_factory=PlatformCopy)
    raw_sections: dict[str, str] = field(default_factory=dict)

    def platform(self, name: str) -> PlatformCopy:
        key = {"yt": "youtube", "ig": "instagram", "tt": "tiktok"}.get(name, name)
        if key not in {"x", "youtube", "tiktok", "instagram"}:
            raise ValueError(f"Unknown platform section: {name}")
        return getattr(self, key)


def is_approved_status(status: str) -> bool:
    """True only when the status field itself starts as APPROVED.

    A file that says "not APPROVED" or "DRAFT — do not treat as approved"
    is not approved. 'APPROVED 2026-11-30' and 'APPROVED by the host on …' are.
    """
    if not status:
        return False
    # Prefer the first meaningful token.
    cleaned = status.strip().lstrip("#*- ").strip()
    # If the line is like "Status: APPROVED …" the caller should already
    # have stripped the label. Still be defensive.
    cleaned = re.sub(r"(?i)^status\s*[:=]\s*", "", cleaned).strip()
    # Reject explicit drafts even if the word APPROVED appears later
    # ("DRAFT, not yet APPROVED").
    first = re.split(r"[\s,;:(—–-]+", cleaned, maxsplit=1)[0]
    if first.upper() == "DRAFT" or first.upper() == "DRAFTS":
        return False
    if first.upper() == "APPROVED":
        return True
    # Bare 'APPROVED' somewhere after fluff like "Copy status: APPROVED (date)"
    if APPROVED_RE.search(cleaned) and not DRAFT_RE.search(cleaned):
        return True
    return False


def _set_field(target: PlatformCopy | dict[str, str], field_name: str, value: str) -> None:
    value = _clean_body(value)
    if not value:
        return
    if isinstance(target, dict):
        if field_name in {"status", "video"} and not target.get(field_name):
            target[field_name] = value.split("\n", 1)[0].strip().strip("`\"'")
        return
    if field_name == "hashtags":
        tags = _split_hashtags(value)
        if tags:
            target.hashtags = tags
        return
    if hasattr(target, field_name):
        current = getattr(target, field_name)
        if not current:
            setattr(target, field_name, value)


def parse_clip_markdown(text: str, source: str | Path | None = None) -> ClipMeta:
    path = Path(source) if source else Path("<memory>")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    preamble: dict[str, str] = {}
    sections: dict[str, dict[str, str]] = {}
    current_section: str | None = None
    current_field: str | None = None
    buf: list[str] = []
    title_line = ""

    def flush() -> None:
        nonlocal buf, current_section, current_field
        body = "\n".join(buf).strip()
        buf = []
        if not body:
            return
        if current_section is None:
            if current_field:
                _set_field(preamble, current_field, body)
            return
        section = sections.setdefault(current_section, {})
        key = current_field or "_body"
        if key in section and section[key]:
            section[key] = section[key] + "\n\n" + body
        else:
            section[key] = body

    for raw in lines:
        heading = HEADING_RE.match(raw)
        if heading:
            flush()
            level = len(heading.group(1))
            label = _strip_heading(heading.group(2))
            norm = _norm(label)
            # Document title (# Clip 1 — …)
            if level == 1 and not title_line:
                title_line = label
                # A top-level "APPROVED …" heading counts as status.
                if _looks_like_status(label) and "status" not in preamble:
                    preamble["status"] = label
            section_key = SECTION_ALIASES.get(norm)
            field_key = FIELD_ALIASES.get(norm)
            if section_key:
                current_section = section_key
                current_field = None
                continue
            if field_key:
                current_field = field_key
                # A top-level Status / Video heading lives in the preamble
                # when we have not entered a platform section yet, or when
                # the field is global.
                if field_key in {"status", "video"} and current_section is None:
                    pass
                continue
            # Headings like "## YouTube Shorts: title, description"
            for alias, key in SECTION_ALIASES.items():
                if norm.startswith(alias):
                    current_section = key
                    current_field = None
                    break
            else:
                # Unknown heading: treat as a field name if we are inside a section.
                if current_section and level >= 3:
                    current_field = re.sub(r"[^a-z0-9]+", "_", norm).strip("_")
                else:
                    current_field = None
            continue

        bold = BOLD_LABEL_RE.match(raw.strip())
        plain = None if bold else PLAIN_LABEL_RE.match(raw.strip())
        label_match = bold or plain
        if label_match:
            norm = _norm(label_match.group(1))
            field_key = FIELD_ALIASES.get(norm)
            rest = label_match.group(2).strip()
            if field_key:
                flush()
                current_field = field_key
                if rest:
                    buf.append(rest)
                    flush()
                    current_field = field_key if field_key not in {"status", "video"} else current_field
                    # After consuming a one-line label, stay in the same section
                    # but clear the field so following paragraphs aren't eaten.
                    if field_key in {"status", "video"}:
                        current_field = None
                continue

        # Catch a loose "Status: …" even when markdown is messy.
        status_hit = STATUS_LINE_RE.search(raw.strip())
        if status_hit and "status" not in preamble:
            preamble["status"] = status_hit.group(1).strip()
            continue

        buf.append(raw)

    flush()

    # Video and status may also live in a section body or the title block.
    full = text
    if "video" not in preamble:
        found = VIDEO_NAME_RE.search(full)
        if found:
            preamble["video"] = found.group(1)
        else:
            # Prefer a filename that looks like the pack's 0N-… clips.
            numbered = re.search(
                r"(?i)\b(\d{2}-[a-z0-9-]+\.(?:mp4|mov|webm|m4v))\b", full
            )
            if numbered:
                preamble["video"] = numbered.group(1)

    if "status" not in preamble:
        for line in lines[:40]:
            if STATUS_LINE_RE.search(line) or (
                _looks_like_status(line) and HEADING_RE.match(line)
            ):
                preamble["status"] = re.sub(
                    r"(?i)^(?:#+\s*)?(?:status\s*[:=]\s*)?", "", line
                ).strip()
                break

    meta = ClipMeta(path=path, title_line=title_line)
    meta.status = preamble.get("status", "").strip()
    meta.video = preamble.get("video", "").strip().strip("`\"'")
    meta.approved = is_approved_status(meta.status)
    meta.raw_sections = {k: "\n".join(f"{fk}: {fv}" for fk, fv in v.items()) for k, v in sections.items()}

    for section_name, fields in sections.items():
        copy = meta.platform(section_name)
        body = fields.get("_body", "")
        for key, value in fields.items():
            if key == "_body":
                continue
            _set_field(copy, key, value)
        # If a section had no subfields, try to interpret the body.
        if body and not any(
            (copy.title, copy.description, copy.caption, copy.main_post)
        ):
            if section_name == "youtube":
                _set_field(copy, "description", body)
            elif section_name == "x":
                _set_field(copy, "main_post", body)
            else:
                _set_field(copy, "caption", body)
        # Hashtags sometimes live only inside the caption/description.
        if not copy.hashtags:
            source_text = " ".join(
                part for part in (copy.caption, copy.description, copy.title) if part
            )
            embedded = re.findall(r"(#\w+)", source_text)
            if embedded:
                copy.hashtags = _split_hashtags(" ".join(embedded))

    return meta


def load_clip_meta(path: str | Path) -> ClipMeta:
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"Metadata file not found: {file_path}")
    text = file_path.read_text(encoding="utf-8")
    return parse_clip_markdown(text, source=file_path)


class NotApprovedError(SystemExit):
    """Raised/exited when a pack file is not marked APPROVED."""


def require_approved(meta: ClipMeta, force: bool = False) -> None:
    if meta.approved or force:
        return
    status = meta.status or "(no status line found)"
    raise NotApprovedError(
        f"Refusing to post {meta.path}: status is {status!r}, not APPROVED. "
        f"Pass --force to override (dry-run included)."
    )


def compose_text(copy: PlatformCopy, platform: str) -> dict[str, Any]:
    """Build the strings actually sent to each API."""
    tags = list(copy.hashtags)
    tag_line = " ".join(tags)

    if platform == "youtube":
        title = (copy.title or copy.caption or "").strip()
        description = (copy.description or copy.caption or "").strip()
        if tag_line and not any(tag.lower() in description.lower() for tag in tags):
            description = (description + "\n\n" + tag_line).strip()
        return {
            "title": title,
            "description": description,
            "tags": [t.lstrip("#") for t in tags],
            "hashtags": tags,
            "pinned_comment": copy.pinned_comment.strip(),
        }

    if platform in {"tiktok", "instagram"}:
        caption = (copy.caption or copy.title or copy.description or "").strip()
        if tag_line and not any(tag.lower() in caption.lower() for tag in tags):
            caption = (caption + "\n\n" + tag_line).strip()
        return {
            "caption": caption,
            "hashtags": tags,
            "cover_text": copy.cover_text.strip(),
            "first_comment": copy.first_comment.strip(),
        }

    if platform == "x":
        return {
            "main_post": (copy.main_post or copy.caption or "").strip(),
            "sources_reply": copy.sources_reply.strip(),
        }

    raise ValueError(f"Unknown platform: {platform}")


def check_text_limits(platform: str, payload: dict[str, Any]) -> list[str]:
    """Return human-readable hard-limit violations for metadata text."""
    problems: list[str] = []
    if platform == "youtube":
        title = payload.get("title") or ""
        desc = payload.get("description") or ""
        if not title:
            problems.append("YouTube title is empty")
        if len(title) > 100:
            problems.append(f"YouTube title is {len(title)} characters (limit 100)")
        if len(desc) > 5000:
            problems.append(f"YouTube description is {len(desc)} characters (limit 5000)")
        if len(payload.get("hashtags") or []) > 60:
            problems.append("YouTube will ignore hashtags if more than 60 are present")
    if platform == "tiktok":
        caption = payload.get("caption") or ""
        # Official limit: 2200 UTF-16 runes.
        runes = len(caption.encode("utf-16-le")) // 2
        if runes > 2200:
            problems.append(f"TikTok caption is {runes} UTF-16 runes (limit 2200)")
    if platform == "instagram":
        caption = payload.get("caption") or ""
        if len(caption) > 2200:
            problems.append(f"Instagram caption is {len(caption)} characters (limit 2200)")
        if len(payload.get("hashtags") or []) > 30:
            problems.append("Instagram Reels allow up to 30 hashtags")
    return problems
