"""YouTube Data API v3: OAuth installed-app flow and videos.insert resumable upload."""

from __future__ import annotations

import json
import os
import random
import sys
import time
from pathlib import Path
from typing import Any

from . import secrets as secrets_mod
from .meta import ClipMeta, compose_text

YOUTUBE_SCOPE_UPLOAD = "https://www.googleapis.com/auth/youtube.upload"
# Broader scope so status.py can call videos.list and so we can post a comment.
YOUTUBE_SCOPE = "https://www.googleapis.com/auth/youtube"
SCOPES = [YOUTUBE_SCOPE]
TOKEN_URI = "https://oauth2.googleapis.com/token"
AUTH_URI = "https://accounts.google.com/o/oauth2/auth"


def _privacy() -> str:
    value = os.environ.get("YOUTUBE_PRIVACY", "public").strip().lower()
    if value not in {"public", "private", "unlisted"}:
        raise ValueError("YOUTUBE_PRIVACY must be public, private or unlisted")
    return value


def _category() -> str:
    return os.environ.get("YOUTUBE_CATEGORY_ID", "27")  # Education


def planned_request(video: Path, meta: ClipMeta) -> dict[str, Any]:
    payload = compose_text(meta.youtube, "youtube")
    body = {
        "snippet": {
            "title": payload["title"],
            "description": payload["description"],
            "tags": payload["tags"] or None,
            "categoryId": _category(),
        },
        "status": {
            "privacyStatus": _privacy(),
            "selfDeclaredMadeForKids": False,
        },
    }
    return {
        "platform": "youtube",
        "endpoint": "youtube.videos.insert (uploadType=resumable, part=snippet,status)",
        "video": str(video),
        "body": body,
        "pinned_comment": payload["pinned_comment"],
        "notes": [
            "A vertical video up to 3 minutes is classified as a Short by format and length; #shorts is not required.",
            "The Data API has no documented method to pin a comment. If a pinned comment is provided, the poster will insert it as a top-level comment after the upload; pin it in YouTube Studio if you want it pinned.",
            "Default quota (as of the 2026-11-23 docs): videos.insert has its own bucket of 100 uploads/day at 1 unit each; other methods share 10,000 units/day.",
        ],
    }


def _google_flow():
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
        from googleapiclient.errors import HttpError
    except ImportError as exc:
        raise SystemExit(
            "YouTube posting needs google-api-python-client and google-auth-oauthlib. "
            "Run: pip install -r requirements.txt"
        ) from exc
    return {
        "InstalledAppFlow": InstalledAppFlow,
        "Credentials": Credentials,
        "Request": Request,
        "build": build,
        "MediaFileUpload": MediaFileUpload,
        "HttpError": HttpError,
    }


def _client_config(client: dict[str, Any]) -> dict[str, Any]:
    if "_raw" in client and "installed" in client["_raw"]:
        return client["_raw"]
    return {
        "installed": {
            "client_id": client["client_id"],
            "client_secret": client["client_secret"],
            "auth_uri": client.get("auth_uri", AUTH_URI),
            "token_uri": client.get("token_uri", TOKEN_URI),
            "redirect_uris": client.get("redirect_uris") or ["http://localhost"],
        }
    }


def run_auth() -> Path:
    g = _google_flow()
    client = secrets_mod.require_client("youtube")
    flow = g["InstalledAppFlow"].from_client_config(_client_config(client), SCOPES)
    creds = flow.run_local_server(
        port=0,
        access_type="offline",
        prompt="consent",
        authorization_prompt_message=(
            "Open this URL in the browser if it does not open itself:\n{url}\n"
        ),
    )
    data = json.loads(creds.to_json())
    path = secrets_mod.save_token("youtube", data)
    print(f"Saved YouTube refresh token to {path} (mode 600).")
    return path


def _credentials() -> Any:
    g = _google_flow()
    token = secrets_mod.load_token("youtube")
    creds = g["Credentials"].from_authorized_user_info(token, SCOPES)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            creds.refresh(g["Request"]())
            secrets_mod.save_token("youtube", json.loads(creds.to_json()))
        else:
            raise SystemExit("YouTube token is missing a refresh token. Run: python auth.py youtube")
    return creds


def _service() -> Any:
    g = _google_flow()
    return g["build"]("youtube", "v3", credentials=_credentials(), cache_discovery=False)


def _resumable_upload(request: Any) -> dict[str, Any]:
    g = _google_flow()
    response = None
    retry = 0
    retriable_status = {500, 502, 503, 504}
    while response is None:
        try:
            print("Uploading to YouTube…")
            _, response = request.next_chunk()
        except g["HttpError"] as err:
            if err.resp.status in retriable_status:
                retry += 1
                if retry > 10:
                    raise
                sleep = random.random() * (2 ** retry)
                print(f"Retryable HTTP {err.resp.status}; sleeping {sleep:.1f}s")
                time.sleep(sleep)
            else:
                raise
        except (OSError, BrokenPipeError) as err:
            retry += 1
            if retry > 10:
                raise
            sleep = random.random() * (2 ** retry)
            print(f"Retryable error {err}; sleeping {sleep:.1f}s")
            time.sleep(sleep)
    if not response or "id" not in response:
        raise RuntimeError(f"YouTube upload returned no video id: {response}")
    return response


def post_video(video: Path, meta: ClipMeta) -> dict[str, Any]:
    g = _google_flow()
    planned = planned_request(video, meta)
    body = planned["body"]
    # googleapiclient rejects None tags; omit instead.
    if body["snippet"].get("tags") is None:
        body["snippet"].pop("tags")
    youtube = _service()
    media = g["MediaFileUpload"](str(video), chunksize=1024 * 1024, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )
    response = _resumable_upload(request)
    video_id = response["id"]
    url = f"https://www.youtube.com/shorts/{video_id}"
    comment_id = None
    comment_error = None
    pinned = planned["pinned_comment"]
    if pinned:
        try:
            thread = youtube.commentThreads().insert(
                part="snippet",
                body={
                    "snippet": {
                        "videoId": video_id,
                        "topLevelComment": {"snippet": {"textOriginal": pinned}},
                    }
                },
            ).execute()
            comment_id = (thread.get("id") or "") or None
            print(
                "Posted the first/pinned-comment text as a top-level comment "
                f"({comment_id}). Pin it in YouTube Studio; the API cannot pin."
            )
        except Exception as exc:  # noqa: BLE001 — comment is optional
            comment_error = str(exc)
            print(f"Uploaded the Short, but could not post the comment: {exc}", file=sys.stderr)
    return {
        "platform": "youtube",
        "post_id": video_id,
        "url": url,
        "raw": {"video": response, "comment_id": comment_id, "comment_error": comment_error},
    }


def fetch_status(video_id: str) -> dict[str, Any]:
    youtube = _service()
    result = youtube.videos().list(
        part="snippet,status,contentDetails,processingDetails",
        id=video_id,
    ).execute()
    items = result.get("items") or []
    if not items:
        return {
            "platform": "youtube",
            "id": video_id,
            "found": False,
            "summary": f"No video found for id {video_id}. It may still be processing, or the id is wrong.",
            "raw": result,
        }
    item = items[0]
    status = item.get("status") or {}
    details = item.get("contentDetails") or {}
    processing = item.get("processingDetails") or {}
    rating = (details.get("contentRating") or {})
    yt_rating = rating.get("ytRating")
    flags = {
        "uploadStatus": status.get("uploadStatus"),
        "privacyStatus": status.get("privacyStatus"),
        "rejectionReason": status.get("rejectionReason"),
        "failureReason": status.get("failureReason"),
        "ytRating": yt_rating,
        "age_restricted": yt_rating == "ytAgeRestricted",
        "embeddable": status.get("embeddable"),
        "madeForKids": status.get("madeForKids"),
        "processingStatus": processing.get("processingStatus"),
        "processingFailureReason": processing.get("processingFailureReason"),
        "processingIssuesAvailability": processing.get("processingIssuesAvailability"),
        "regionRestriction": details.get("regionRestriction"),
        "contentRating": rating,
    }
    notes = []
    if flags["age_restricted"]:
        notes.append("AGE RESTRICTED: contentDetails.contentRating.ytRating is ytAgeRestricted.")
    if flags["uploadStatus"] in {"rejected", "failed", "deleted"}:
        notes.append(
            f"Upload status is {flags['uploadStatus']}"
            + (f" (rejectionReason={flags['rejectionReason']})" if flags["rejectionReason"] else "")
            + (f" (failureReason={flags['failureReason']})" if flags["failureReason"] else "")
        )
    if flags["privacyStatus"] == "private":
        notes.append("privacyStatus is private.")
    if not notes:
        notes.append("No age-restriction, rejection or failed uploadStatus in the API response.")
    return {
        "platform": "youtube",
        "id": video_id,
        "found": True,
        "url": f"https://www.youtube.com/shorts/{video_id}",
        "flags": flags,
        "summary": " ".join(notes),
        "raw": item,
    }
