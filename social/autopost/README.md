# Autopost

Self-hosted poster for Scary Hours Podcast short clips. It publishes through
the official APIs only:

- YouTube Shorts — YouTube Data API v3 `videos.insert` (resumable upload)
- TikTok — Content Posting API, Direct Post with `FILE_UPLOAD`
- Instagram Reels — Instagram Graph API (`media` + `media_publish`, resumable
  upload via `rupload.facebook.com`)

X is handled by a separate connector. This tool does not post to X and will
not post X Viral's sources replies.

## Commands

```bash
cd social/autopost
python3 check_specs.py --all
python3 post.py --platform youtube --video /path/to/clip.mp4 --meta /path/to/clip-01.md --dry-run
python3 auth.py youtube        # one-time OAuth, after the developer app exists
python3 post.py --platform youtube --video /path/to/clip.mp4 --meta /path/to/clip-01.md
python3 status.py --platform youtube --id VIDEO_ID
python3 status.py --from-log
```

`--meta` points at an X Viral copy-pack file. Those will live in
`$AUTOPOST_META_DIR/clip-0N-*.md` (defaults to `packs/` in this folder). Until those files exist, the
parser fixtures in `fixtures/` are what dry-runs use.

The poster refuses a file whose status is not `APPROVED`, unless you pass
`--force`.

After a live post it prints a record and appends it to `posted-log.jsonl`
with the timestamp in ET.

## Setup

Follow [SETUP.md](SETUP.md). Create the developer apps yourself, then hand the
client IDs and secrets back in a secure form, not in chat. Run `python3 auth.py <platform>`
once per platform to store refresh tokens in `secrets/` (mode 600, gitignored).

## Privacy

Never put the host's personal name in captions, files, logs or messages to
other agents. Refer to the host only as "the host".
