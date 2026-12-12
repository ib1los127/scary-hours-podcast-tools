#!/usr/bin/env python3
"""ve_encode: every ffmpeg encode setting in one place.

Profiles
  final   One-pass x264, preset medium, 14 Mb/s average, 16 Mb/s cap (same cap as make.sh).
          make.sh ran two passes at preset slow. Two passes read and colour-convert the whole
          lossless master twice; on a 25 s stand-in clip one pass took 50 s against 112 s
          (2.2x faster) with the same camera PSNR and a bitrate inside gate 31's band.
  proxy   540x960, preset veryfast, for the host to approve the cut before the full build.
  nvenc   For the host's PC (RTX 3080): h264_nvenc, same bitrate. NOT TESTED here (no GPU).

Two ways to use it
  1. encode(master, out, profile): reads the lossless master, as make.sh does today.
  2. tee_cmd(W, H, fps, master, final): one ffmpeg that takes raw RGB frames on stdin
     (what build.py already pipes to ffv1) and writes BOTH the lossless master and the
     final H.264 in the same pass, so the master is never read back. build.py swaps its
     encoder command for this list; nothing else in build.py changes.
"""
import shlex, subprocess, sys

VF = ("scale=out_color_matrix=bt709:out_range=tv:"
      "flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p")
COLOR = ["-colorspace", "bt709", "-color_primaries", "bt709",
         "-color_trc", "bt709", "-color_range", "tv"]

PROFILES = {
    "final": ["-c:v", "libx264", "-preset", "medium", "-profile:v", "high",
              "-b:v", "14M", "-maxrate", "16M", "-bufsize", "16M", "-g", "60", *COLOR],
    "slow2pass": None,   # the old make.sh settings, kept for comparison runs only
    "proxy": ["-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high",
              "-crf", "23", "-g", "60", *COLOR],
    "nvenc": ["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-profile:v", "high",
              "-rc", "vbr", "-b:v", "14M", "-maxrate", "16M", "-bufsize", "16M",
              "-g", "60", "-bf", "2", *COLOR],
}
OLD = ["-c:v", "libx264", "-preset", "slow", "-profile:v", "high",
       "-b:v", "14M", "-maxrate", "16M", "-bufsize", "16M", "-g", "60", *COLOR]


def vf_for(profile):
    return VF.replace("scale=", "scale=540:960:", 1) if profile == "proxy" else VF


def encode(master, out, profile="final", passlog=None):
    """Encode the lossless master to an H.264 video-only file. Returns the ffmpeg commands run."""
    base = ["ffmpeg", "-v", "error", "-y", "-i", master, "-vf", vf_for(profile)]
    if profile == "slow2pass":
        pl = passlog or out + ".x264pass"
        cmds = [base + OLD + ["-pass", "1", "-passlogfile", pl, "-an", "-f", "null", "-"],
                base + OLD + ["-pass", "2", "-passlogfile", pl, "-an", out]]
    else:
        cmds = [base + PROFILES[profile] + ["-an", out]]
    for c in cmds:
        subprocess.run(c, check=True)
    return cmds


def mux(video, wav, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", wav,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac",
                    "-b:a", "192k", "-ar", "48000",
                    "-movflags", "+faststart+negative_cts_offsets", "-shortest", out],
                   check=True)


def tee_cmd(w, h, fps, master, final, profile="final", pix_in="rgb24"):
    """ffmpeg command for build.py: raw frames on stdin -> lossless master + final H.264."""
    p = PROFILES[profile]
    return ["ffmpeg", "-v", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", pix_in, "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
            "-filter_complex", f"[0:v]split=2[m][f];[f]{vf_for(profile)}[fo]",
            "-map", "[m]", "-c:v", "ffv1", "-level", "3", "-slices", "16", "-an", master,
            "-map", "[fo]", *p, "-an", final]


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: ve_encode.py MASTER OUT [final|proxy|nvenc|slow2pass]")
    for c in encode(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "final"):
        print(shlex.join(c))
