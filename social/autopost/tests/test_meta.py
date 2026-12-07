#!/usr/bin/env python3
"""Parser and approval-gate tests. No network, no credentials."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lib.meta import (  # noqa: E402
    check_text_limits,
    compose_text,
    is_approved_status,
    load_clip_meta,
    parse_clip_markdown,
    require_approved,
)


class ApprovalTests(unittest.TestCase):
    def test_approved_forms(self) -> None:
        self.assertTrue(is_approved_status("APPROVED"))
        self.assertTrue(is_approved_status("APPROVED 2026-11-30"))
        self.assertTrue(is_approved_status("APPROVED (2026-11-30)"))
        self.assertTrue(is_approved_status("approved 2026-11-30"))
        self.assertTrue(is_approved_status("APPROVED by the host on 2026-11-30"))
        self.assertTrue(is_approved_status("Copy status: APPROVED (Nov 30, 2026)"))

    def test_draft_forms(self) -> None:
        self.assertFalse(is_approved_status(""))
        self.assertFalse(is_approved_status("DRAFT"))
        self.assertFalse(is_approved_status("DRAFTS ONLY"))
        self.assertFalse(is_approved_status("DRAFT, not yet APPROVED"))
        self.assertFalse(is_approved_status("Status: DRAFT"))


class FixtureParseTests(unittest.TestCase):
    def test_clip_01_standard_headings(self) -> None:
        meta = load_clip_meta(ROOT / "fixtures/clip-01-gog-magog.md")
        self.assertTrue(meta.approved)
        self.assertEqual(meta.video, "01-gog-magog-stones-v5.mp4")
        self.assertEqual(meta.youtube.title, "Gog and Magog are rocks now?")
        self.assertIn("#Quran", meta.youtube.hashtags)
        self.assertTrue(meta.tiktok.caption.startswith("Gog and Magog"))
        self.assertEqual(meta.instagram.cover_text, "Gog and Magog are rocks now?")
        self.assertTrue(meta.x.main_post.startswith("Gog and Magog"))

    def test_clip_02_draft_is_refused(self) -> None:
        meta = load_clip_meta(ROOT / "fixtures/clip-02-preservation-memory.md")
        self.assertFalse(meta.approved)
        self.assertEqual(meta.video, "02-preservation-memory-v2.mp4")
        self.assertEqual(meta.youtube.title, "Perfect memory?")
        with self.assertRaises(SystemExit):
            require_approved(meta, force=False)
        require_approved(meta, force=True)  # should not raise

    def test_clip_03_path_in_clip_field(self) -> None:
        meta = load_clip_meta(ROOT / "fixtures/clip-03-jihad-defensive-only.md")
        self.assertTrue(meta.approved)
        self.assertTrue(meta.video.endswith("03-jihad-defensive-only-v3.mp4"))

    def test_clip_04_lowercase_status(self) -> None:
        meta = load_clip_meta(ROOT / "fixtures/clip-04-ibn-taymiyya.md")
        self.assertTrue(meta.approved)
        self.assertEqual(meta.video, "04-ibn-taymiyya-v2.mp4")
        self.assertIn("Iqtida", meta.youtube.title)

    def test_clip_05_status_in_fence(self) -> None:
        meta = load_clip_meta(ROOT / "fixtures/clip-05-womens-rights.md")
        self.assertTrue(meta.approved)
        self.assertEqual(meta.video, "05-womens-rights-compilation.mp4")
        yt = compose_text(meta.youtube, "youtube")
        self.assertLessEqual(len(yt["title"]), 100)
        self.assertTrue(any(tag.startswith("#") for tag in yt["hashtags"]))
        self.assertEqual(check_text_limits("youtube", yt), [])


class MessyFormatTests(unittest.TestCase):
    def test_alternate_heading_names(self) -> None:
        text = """
# Something

**Status:** APPROVED — 2026-11-29
Video file: `clip-demo.mp4`

## YouTube Short
Title: Hello world
Description:
A one-line description
#tagone #tagtwo

Pinned comment: pin me

## TT
Caption: Hello on TikTok
Cover: COVER
First comment: hi

## IG Reels
### Caption
Hello on Instagram
### Hashtags
tagone, tagtwo
"""
        meta = parse_clip_markdown(text)
        self.assertTrue(meta.approved)
        self.assertEqual(meta.video, "clip-demo.mp4")
        self.assertEqual(meta.youtube.title, "Hello world")
        self.assertIn("#tagone", meta.youtube.hashtags)
        self.assertEqual(meta.tiktok.cover_text, "COVER")
        self.assertEqual(meta.instagram.caption, "Hello on Instagram")
        self.assertEqual(meta.instagram.hashtags, ["#tagone", "#tagtwo"])


if __name__ == "__main__":
    unittest.main()
