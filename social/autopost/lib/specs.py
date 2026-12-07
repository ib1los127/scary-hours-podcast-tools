"""Check a local video against official YouTube, TikTok and Instagram specs."""

from __future__ import annotations

import json
import struct
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Official limits, cited in SETUP.md and in each check's "source" field.
YOUTUBE = {
    "max_duration_s": 180,  # Shorts: square or vertical, up to 3 minutes
    "max_file_bytes": 256 * 1024 * 1024 * 1024,  # API / general upload cap
    "max_edge_px": 1080,  # Help: Shorts upload at a maximum resolution of 1080p
    "min_aspect_vertical_or_square": True,
}
TIKTOK = {
    "formats": {"mp4", "mov", "webm"},
    "codecs": {"h264", "avc1", "h265", "hevc", "vp8", "vp9"},
    "min_fps": 23,
    "max_fps": 60,
    "min_edge_px": 360,
    "max_edge_px": 4096,
    "max_duration_s_api": 600,  # initialize upload: 10 minutes
    "typical_max_duration_s": 180,  # most creators can post 3 minutes
    "max_file_bytes": 4 * 1024 * 1024 * 1024,
}
INSTAGRAM = {
    "formats": {"mp4", "mov"},
    "video_codecs": {"h264", "avc1", "hevc", "h265"},
    "audio_codec": "aac",
    "audio_sample_rate": 48000,
    "min_fps": 23,
    "max_fps": 60,
    "chroma": "yuv420p",
    "min_duration_s": 3,
    "max_duration_s": 15 * 60,
    "max_file_bytes": 300 * 1024 * 1024,
    "max_video_bitrate": 25_000_000,
    "audio_bitrate_doc": 128_000,  # documented target; often a recommendation
    "min_aspect": 0.01,
    "max_aspect": 10.0,
    "recommended_aspect": 9 / 16,
}


@dataclass
class Issue:
    level: str  # "fail" or "warn"
    platform: str
    message: str


@dataclass
class Probe:
    path: Path
    exists: bool = False
    error: str = ""
    format_name: str = ""
    duration_s: float = 0.0
    size_bytes: int = 0
    bit_rate: int = 0
    video_codec: str = ""
    audio_codec: str = ""
    width: int = 0
    height: int = 0
    pix_fmt: str = ""
    fps: float = 0.0
    field_order: str = ""
    video_bit_rate: int = 0
    audio_bit_rate: int = 0
    audio_sample_rate: int = 0
    audio_channels: int = 0
    moov_before_mdat: bool | None = None
    has_edit_list: bool | None = None
    edit_list_note: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def aspect(self) -> float:
        if self.height <= 0:
            return 0.0
        return self.width / self.height

    @property
    def is_vertical_or_square(self) -> bool:
        return self.height >= self.width > 0

    @property
    def is_nine_sixteen(self) -> bool:
        if self.height <= 0:
            return False
        return abs(self.aspect - 9 / 16) < 0.02


def _run_ffprobe(path: Path) -> dict[str, Any]:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=filename,duration,size,bit_rate,format_name",
        "-show_entries",
        "stream=index,codec_type,codec_name,profile,width,height,pix_fmt,"
        "avg_frame_rate,r_frame_rate,bit_rate,sample_rate,channels,field_order,"
        "color_space,is_avc",
        "-of",
        "json",
        str(path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"ffprobe failed on {path}")
    return json.loads(result.stdout)


def _fps(value: str | None) -> float:
    if not value or value in {"0/0", "N/A"}:
        return 0.0
    if "/" in value:
        num, den = value.split("/", 1)
        try:
            return float(num) / float(den) if float(den) else 0.0
        except ValueError:
            return 0.0
    try:
        return float(value)
    except ValueError:
        return 0.0


def _walk_mp4_boxes(path: Path) -> tuple[bool | None, bool | None, str]:
    """Return (moov_before_mdat, has_edit_list, note). Non-MP4 → (None, None, '')."""
    try:
        size = path.stat().st_size
        moov_at = None
        mdat_at = None
        elst_notes: list[str] = []

        def walk(handle, end: int) -> None:
            nonlocal moov_at, mdat_at
            while handle.tell() < end:
                start = handle.tell()
                header = handle.read(8)
                if len(header) < 8:
                    break
                box_size, typ = struct.unpack(">I4s", header)
                try:
                    kind = typ.decode("ascii")
                except UnicodeDecodeError:
                    kind = typ.decode("latin1")
                hdr = 8
                if box_size == 1:
                    wide = handle.read(8)
                    if len(wide) < 8:
                        break
                    box_size = struct.unpack(">Q", wide)[0]
                    hdr = 16
                elif box_size == 0:
                    box_size = end - start
                if box_size < hdr:
                    break
                if kind == "moov" and moov_at is None:
                    moov_at = start
                if kind == "mdat" and mdat_at is None:
                    mdat_at = start
                if kind == "elst":
                    payload_len = box_size - hdr
                    payload = handle.read(payload_len)
                    if len(payload) >= 8:
                        ver = payload[0]
                        count = struct.unpack(">I", payload[4:8])[0]
                        pos = 8
                        entries = []
                        for _ in range(min(count, 8)):
                            if ver == 1 and pos + 20 <= len(payload):
                                seg, media, rate, frac = struct.unpack(
                                    ">QqHH", payload[pos : pos + 20]
                                )
                                pos += 20
                            elif pos + 12 <= len(payload):
                                seg, media, rate, frac = struct.unpack(
                                    ">IiHH", payload[pos : pos + 12]
                                )
                                pos += 12
                            else:
                                break
                            entries.append(
                                f"duration={seg}, media_time={media}, rate={rate}.{frac}"
                            )
                        elst_notes.append(
                            "elst v{0} ({1})".format(ver, "; ".join(entries) or f"{count} entries")
                        )
                    handle.seek(start + box_size)
                    continue
                if kind in {"moov", "trak", "mdia", "minf", "stbl", "edts", "moof"}:
                    walk(handle, start + box_size)
                    handle.seek(start + box_size)
                else:
                    handle.seek(start + box_size)

        with path.open("rb") as handle:
            walk(handle, size)
        moov_before = None
        if moov_at is not None and mdat_at is not None:
            moov_before = moov_at < mdat_at
        note = "; ".join(elst_notes)
        return moov_before, bool(elst_notes), note
    except OSError:
        return None, None, ""


def probe_video(path: str | Path) -> Probe:
    file_path = Path(path)
    info = Probe(path=file_path)
    if not file_path.is_file():
        info.error = f"Video file not found: {file_path}"
        return info
    info.exists = True
    info.size_bytes = file_path.stat().st_size
    try:
        raw = _run_ffprobe(file_path)
    except (RuntimeError, json.JSONDecodeError, FileNotFoundError) as exc:
        info.error = str(exc)
        return info
    info.raw = raw
    fmt = raw.get("format") or {}
    info.format_name = str(fmt.get("format_name") or "")
    try:
        info.duration_s = float(fmt.get("duration") or 0)
    except (TypeError, ValueError):
        info.duration_s = 0.0
    try:
        info.bit_rate = int(fmt.get("bit_rate") or 0)
    except (TypeError, ValueError):
        info.bit_rate = 0
    for stream in raw.get("streams") or []:
        kind = stream.get("codec_type")
        if kind == "video" and not info.video_codec:
            info.video_codec = str(stream.get("codec_name") or "")
            info.width = int(stream.get("width") or 0)
            info.height = int(stream.get("height") or 0)
            info.pix_fmt = str(stream.get("pix_fmt") or "")
            info.field_order = str(stream.get("field_order") or "")
            info.fps = _fps(stream.get("avg_frame_rate")) or _fps(stream.get("r_frame_rate"))
            try:
                info.video_bit_rate = int(stream.get("bit_rate") or 0)
            except (TypeError, ValueError):
                info.video_bit_rate = 0
        elif kind == "audio" and not info.audio_codec:
            info.audio_codec = str(stream.get("codec_name") or "")
            try:
                info.audio_sample_rate = int(stream.get("sample_rate") or 0)
            except (TypeError, ValueError):
                info.audio_sample_rate = 0
            info.audio_channels = int(stream.get("channels") or 0)
            try:
                info.audio_bit_rate = int(stream.get("bit_rate") or 0)
            except (TypeError, ValueError):
                info.audio_bit_rate = 0
    moov, elst, note = _walk_mp4_boxes(file_path)
    info.moov_before_mdat = moov
    info.has_edit_list = elst
    info.edit_list_note = note
    return info


def _container(probe: Probe) -> set[str]:
    names = {part.strip().lower() for part in probe.format_name.split(",") if part.strip()}
    suffix = probe.path.suffix.lower().lstrip(".")
    if suffix:
        names.add(suffix)
    return names


def check_platform(probe: Probe, platform: str) -> list[Issue]:
    issues: list[Issue] = []

    def fail(message: str) -> None:
        issues.append(Issue("fail", platform, message))

    def warn(message: str) -> None:
        issues.append(Issue("warn", platform, message))

    if probe.error:
        fail(probe.error)
        return issues

    if platform == "youtube":
        if probe.duration_s <= 0:
            fail("Duration is missing or zero")
        elif probe.duration_s > YOUTUBE["max_duration_s"] + 0.05:
            fail(
                f"Duration {probe.duration_s:.2f}s is over the 3-minute Shorts limit "
                f"(YouTube Help: Upload YouTube Shorts)"
            )
        if not probe.is_vertical_or_square:
            fail(
                f"Aspect {probe.width}x{probe.height} is wider than tall; "
                f"Shorts must be square or vertical"
            )
        elif not probe.is_nine_sixteen:
            warn(
                f"Aspect {probe.width}x{probe.height} is vertical but not 9:16; "
                f"9:16 is the usual Shorts frame"
            )
        # 1080p vertical is 1080x1920. Warn only if the short edge exceeds 1080.
        if min(probe.width, probe.height) > YOUTUBE["max_edge_px"]:
            warn(
                f"Resolution {probe.width}x{probe.height} is above 1080p "
                f"(short edge {min(probe.width, probe.height)} > 1080); "
                f"YouTube Help says Shorts upload at a maximum of 1080p"
            )
        if probe.size_bytes > YOUTUBE["max_file_bytes"]:
            fail("File is over the 256 GB YouTube upload cap")

    elif platform == "tiktok":
        containers = _container(probe)
        if not containers & TIKTOK["formats"]:
            fail(
                f"Container {probe.format_name or probe.path.suffix} is not MP4, WebM or MOV "
                f"(TikTok Media Transfer Guide)"
            )
        if probe.video_codec and probe.video_codec.lower() not in TIKTOK["codecs"]:
            fail(
                f"Video codec {probe.video_codec} is not H.264, H.265, VP8 or VP9 "
                f"(TikTok Media Transfer Guide)"
            )
        if probe.fps and not (TIKTOK["min_fps"] - 0.05 <= probe.fps <= TIKTOK["max_fps"] + 0.05):
            fail(f"Frame rate {probe.fps:.2f} FPS is outside 23–60 FPS")
        if probe.width and probe.height:
            if min(probe.width, probe.height) < TIKTOK["min_edge_px"]:
                fail(f"Edge {min(probe.width, probe.height)}px is under the 360px minimum")
            if max(probe.width, probe.height) > TIKTOK["max_edge_px"]:
                fail(f"Edge {max(probe.width, probe.height)}px is over the 4096px maximum")
        if probe.duration_s > TIKTOK["max_duration_s_api"] + 0.05:
            fail(f"Duration {probe.duration_s:.2f}s is over the 10-minute API upload cap")
        elif probe.duration_s > TIKTOK["typical_max_duration_s"] + 0.05:
            warn(
                f"Duration {probe.duration_s:.2f}s is over 3 minutes; "
                f"some accounts are capped at 3 minutes (creator_info.max_video_post_duration_sec)"
            )
        if probe.size_bytes > TIKTOK["max_file_bytes"]:
            fail("File is over the 4 GB TikTok cap")
        if not probe.is_nine_sixteen:
            warn(
                f"Aspect {probe.width}x{probe.height} is not 9:16; "
                f"vertical 9:16 is the usual feed frame"
            )

    elif platform == "instagram":
        containers = _container(probe)
        if not containers & INSTAGRAM["formats"]:
            fail("Container must be MP4 or MOV (Instagram Reel specifications)")
        if probe.video_codec and probe.video_codec.lower() not in INSTAGRAM["video_codecs"]:
            fail(f"Video codec {probe.video_codec} is not H.264 or HEVC")
        if probe.audio_codec and probe.audio_codec.lower() != INSTAGRAM["audio_codec"]:
            fail(f"Audio codec {probe.audio_codec} is not AAC")
        if probe.audio_sample_rate and probe.audio_sample_rate != INSTAGRAM["audio_sample_rate"]:
            warn(
                f"Audio sample rate is {probe.audio_sample_rate} Hz; "
                f"Instagram documents 48 kHz"
            )
        if probe.fps and not (
            INSTAGRAM["min_fps"] - 0.05 <= probe.fps <= INSTAGRAM["max_fps"] + 0.05
        ):
            fail(f"Frame rate {probe.fps:.2f} FPS is outside 23–60 FPS")
        if probe.pix_fmt and probe.pix_fmt not in {"yuv420p", "yuv420p10le"}:
            warn(f"Pixel format {probe.pix_fmt} is not 4:2:0 (yuv420p)")
        if probe.field_order and probe.field_order not in {"progressive", "unknown", ""}:
            warn(f"Field order is {probe.field_order}; Instagram asks for progressive scan")
        if probe.duration_s + 0.05 < INSTAGRAM["min_duration_s"]:
            fail(f"Duration {probe.duration_s:.2f}s is under the 3-second Reel minimum")
        if probe.duration_s > INSTAGRAM["max_duration_s"] + 0.05:
            fail(f"Duration {probe.duration_s:.2f}s is over the 15-minute Reel maximum")
        if probe.size_bytes > INSTAGRAM["max_file_bytes"]:
            fail("File is over the 300 MB Instagram Reel cap")
        if probe.video_bit_rate and probe.video_bit_rate > INSTAGRAM["max_video_bitrate"]:
            fail(
                f"Video bitrate {probe.video_bit_rate / 1e6:.2f} Mbps is over the 25 Mbps maximum"
            )
        if probe.audio_bit_rate and probe.audio_bit_rate > INSTAGRAM["audio_bitrate_doc"] * 1.05:
            warn(
                f"Audio bitrate is {probe.audio_bit_rate / 1000:.0f} kbps; "
                f"Instagram's Reel spec lists 128 kbps. This is often treated as a "
                f"target rather than a hard reject, but it is above the documented value."
            )
        if probe.width and probe.height:
            aspect = probe.aspect
            if not (INSTAGRAM["min_aspect"] <= aspect <= INSTAGRAM["max_aspect"]):
                fail(f"Aspect {probe.width}:{probe.height} is outside 0.01:1–10:1")
            elif not probe.is_nine_sixteen:
                warn(
                    f"Aspect {probe.width}x{probe.height} is not 9:16; "
                    f"Instagram recommends 9:16 to avoid cropping or blank space"
                )
        if probe.moov_before_mdat is False:
            fail(
                "The moov atom is after mdat; Instagram requires the moov atom at the front of the file"
            )
        if probe.has_edit_list:
            warn(
                f"File contains an edit list ({probe.edit_list_note or 'elst'}). "
                f"Instagram's Reel spec says 'no edit lists'. These clips use a "
                f"typical encoder-delay media_time (often 1024) rather than a "
                f"creative trim; Instagram often still accepts them, but it is a "
                f"spec mismatch."
            )
    else:
        fail(f"Unknown platform: {platform}")

    return issues


def check_video(path: str | Path, platforms: list[str] | None = None) -> dict[str, Any]:
    platforms = platforms or ["youtube", "tiktok", "instagram"]
    probe = probe_video(path)
    issues = [item for name in platforms for item in check_platform(probe, name)]
    return {
        "probe": probe,
        "issues": issues,
        "failed_platforms": sorted(
            {item.platform for item in issues if item.level == "fail"}
        ),
        "ok": not any(item.level == "fail" for item in issues) and not probe.error,
    }


def format_probe(probe: Probe) -> str:
    if probe.error and not probe.exists:
        return probe.error
    size_mb = probe.size_bytes / (1024 * 1024)
    ratio = f"{probe.width}x{probe.height}"
    aspect = "9:16" if probe.is_nine_sixteen else f"{probe.aspect:.3f}"
    moov = "yes" if probe.moov_before_mdat else ("no" if probe.moov_before_mdat is False else "n/a")
    bits = []
    if probe.video_bit_rate:
        bits.append(f"v {probe.video_bit_rate / 1e6:.2f} Mbps")
    if probe.audio_bit_rate:
        bits.append(f"a {probe.audio_bit_rate / 1000:.0f} kbps")
    return (
        f"{probe.path.name}: {probe.duration_s:.2f}s, {ratio} ({aspect}), "
        f"{probe.video_codec}/{probe.audio_codec or 'no-audio'}, {probe.fps:.2f} fps, "
        f"{size_mb:.1f} MB, moov-at-front={moov}"
        + (f", {', '.join(bits)}" if bits else "")
    )
