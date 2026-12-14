# Scary Hours Podcast production tools

This repository is a selection of the working tools used to produce the [Scary Hours Podcast](https://scaryhourspodcast.com): cutting and checking short clips and long-form videos, styling argument pages on the WordPress site, building those pages as Gutenberg blocks, and posting approved short clips to YouTube, TikTok, and Instagram through the official APIs.

The tooling was built with AI agents directed by the host. What is here is real production code, not a from-scratch rewrite. Some paths that originally pointed at a private work machine have been replaced with environment variables or local defaults so the repo can be used elsewhere. This package does not include raw recordings, finished videos, music, fonts, API credentials, or private notes.

## What's in each folder

| Folder | What it is |
| --- | --- |
| `video/lib/` | Shared helpers for WAV I/O, text drawing, synthesized SFX, and the house endcard. |
| `video/templates/` | Generators for labels, stamp plates, caption layers, source cards, and host/guest name tiles. |
| `video/gates/` | Quality checks on a finished vertical MP4 (size, loudness, true peak, end hold, plus optional trolling-timeline checks). |
| `video/longform_gates.py` | Quality checks on a finished long-form episode, review, or explainer. |
| `video/clip-template/` | Locked vertical clip pipeline: face-tracked speaker band, live source footage or a static card, captions from a verified word list, loudness-normalized voice, and a gate set. |
| `video/presets/` | Default short-clip style JSON and ASS caption headers, plus a localized example clip spec. |
| `video/brand/` | The podcast logo (white for dark backgrounds, black for light). |
| `video/fonts/` | Not included. See that folder's README for the Google Fonts to download. |
| `video/audio-diagnostics/` | Read-only PowerShell probes for a Windows Voicemeeter / Focusrite streaming setup. |
| `wordpress-design/` | CSS (and one small JS file) used to style the public site: the black-and-white redesign, readability fixes, quote blocks, a homepage objections band, and long-page fold/rail behavior. |
| `content-tools/` | Python helpers that emit WordPress Gutenberg block markup for argument pages, plus a Puppeteer script that inspects the site's subscribe overlay. |
| `social/autopost/` | A self-hosted poster for approved short clips to YouTube Shorts, TikTok, and Instagram Reels. It does not post to X. Credentials are read from environment variables or a gitignored `secrets/` folder. |
| `bid-reviewer/` | A Node.js test app for reviewing construction bids: it sends one bid drawing set (PDF) to the Claude API, with zoomed image tiles of the mechanical sheets, and shows the materials list, the trade-conflict "hits" and what the run cost. See that folder's README. |

## Requirements

- Python 3.10+
- [ffmpeg](https://ffmpeg.org/) and `ffprobe` on your `PATH` (needed for almost all video scripts)
- Video Python packages: `pip install -r requirements-video.txt`
- Autopost, only if you will use the poster: `pip install -r social/autopost/requirements.txt`
- Fonts listed in `video/fonts/README.md`, saved into `video/fonts/`, before you render labels, stamps, endcards, or clip-template captions
- The clip-template's chin/face gates also need a [YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) ONNX model at `$YUNET_MODEL` (default: `video/clip-template/models/yunet.onnx`)
- The overlay check needs Node.js, `puppeteer-core`, and a Chrome/Chromium binary

## How to run the scripts

Run these from the repository root unless a command says otherwise.

### Endcard still

```bash
PYTHONPATH=video python3 -m lib.endcard --out ./house-outro-still.png
```

### Label or stamp

```bash
PYTHONPATH=video python3 video/templates/label.py --text "EXAMPLE TEXT" --out ./label.png
PYTHONPATH=video python3 video/templates/stamp.py --text "WHAT DO YOU CALL IT?" --n 5 --of 8 --out ./stamp.png
```

### Synthesize the canned SFX WAVs

```bash
PYTHONPATH=video python3 video/lib/render_sfx.py
```

This writes vine-boom, alert, slam, and related hits into `video/sfx/` (that folder is created on the fly; the WAVs are not stored in this repo).

### Vertical-clip gates (loudness only)

```bash
python3 video/gates/check.py --video some.mp4 --basic
```

With a timeline/config JSON (see `video/gates/examples/troll-alpha-omega-v10.json`, whose paths are placeholders):

```bash
python3 video/gates/check.py --video ./examples/finished-clip.mp4 \
  --config video/gates/examples/troll-alpha-omega-v10.json \
  --out ./gate-report.json
```

### Long-form gates

```bash
python3 video/longform_gates.py VIDEO.mp4 --profile episode
```

Profiles are `episode` (default), `review`, and `explainer`. To also check that the house intro appears after the cold-open hook, set `LONGFORM_INTRO` to that intro file. Without it, that one check is skipped and is not counted as a pass. Optional `--sidecar plan.json` adds hook, re-hook, chapter, and end-screen checks from numbers you supply.

### Vertical clip-template

1. Put fonts in `video/fonts/` and, if you use face tracking, a YuNet model at `$YUNET_MODEL`.
2. Point the sources and work directory at your own files:

```bash
export CLIP_SOURCE_A=/path/to/source-a.mp4
export CLIP_SOURCE_B=/path/to/source-b.mp4
export CLIP_WORK=video/clip-template/work
export CLIP_OUT_DIR=video/clip-template/out
# optional mix assets
export CLIP_MUSIC=/path/to/music.mp3
export CLIP_OUTRO_VO=/path/to/outro-vo.wav
export CLIP_SCRATCH_SFX=/path/to/scratch.wav
```

3. Edit `video/clip-template/pieces_def.py` (cut points, word fixes) and `video/clip-template/specs.py` (cards and plates) for your clip.
4. Put a word-alignment JSON at `$CLIP_WORK/align_words.json`.
5. Render and check:

```bash
cd video/clip-template
bash run_all.sh v4 c1
python render.py c1 v4 noop
python gates.py c1 v4
```

`rms.py` can print a short RMS envelope to help choose cut points: `python rms.py 1 12.0 14.0` (source 1 or 2, start and end in seconds).

### Windows audio diagnostics

On the streaming PC, in PowerShell, run any of the scripts in `video/audio-diagnostics/`. They only read device and Voicemeeter state; they do not change settings.

### WordPress design CSS

The main site skin is `wordpress-design/shp-redesign.css`. Additional CSS in that folder covers readability, quote styling, a homepage objections band, and a few page-specific fixes. `wordpress-design/long-pages/sample.js` starts evidence folds closed on phones, opens a fold when a link points inside it, and marks the current argument in the side rail. These files are meant to be pasted into the site's custom CSS/JS; this repo does not publish them for you.

### Gutenberg helpers

`content-tools/wplib.py` and `content-tools/qp_lib.py` are imported by page-build scripts to emit block markup. If you use their image helpers, set `WP_UPLOADS_BASE` to your public uploads URL (it defaults to `https://scaryhourspodcast.com/wp-content/uploads/`).

### Subscribe overlay check

```bash
# after npm install puppeteer-core, and with Chrome installed
node content-tools/subscribe-overlay-check.js
```

This opens the public homepage on a phone-sized viewport, waits for the Jetpack subscribe overlay, prints computed colors, and writes `popup.png` in the current directory.

### Autopost

```bash
cd social/autopost
pip install -r requirements.txt
python3 check_specs.py --all
python3 post.py --platform youtube --video /path/to/clip.mp4 --meta ./fixtures/clip-01-gog-magog.md --dry-run
```

Live posting needs developer apps that you create yourself. Follow `social/autopost/SETUP.md`, then hand client IDs and secrets in a secure form (not in chat). `python3 auth.py <platform>` stores refresh tokens in `secrets/` (mode 600, gitignored). The poster refuses a file whose status is not `APPROVED` unless you pass `--force`. It does not post to X.

### Bid reviewer

```bash
cd bid-reviewer
npm install
ANTHROPIC_API_KEY=... APP_PASSWORD=... npm start
```

Then open http://localhost:3000. Both values are read from the environment; never put them in a file. Each run spends API credits. Runs are logged to `bid-reviewer/data/`, which is gitignored.

## What this repo is not

It is not a complete dump of the production machine. Raw footage, transcripts, finished renders, music, font files, API tokens, and internal briefs stay out. One-off scripts that built a single page or a single day's analytics pull were also left out, because they are not reusable as published tools.

## License

MIT. See `LICENSE`. Third-party fonts, if you add them, keep their own licenses (SIL Open Font License for the Google Fonts listed in `video/fonts/README.md`). The logo is the Scary Hours Podcast wordmark; do not recolor or stretch it without permission.
