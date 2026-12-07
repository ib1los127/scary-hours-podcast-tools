"""TikTok Content Posting API: OAuth v2 + direct post with FILE_UPLOAD."""

from __future__ import annotations

import hashlib
import os
import secrets as pysecrets
import sys
import time
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Any

from . import secrets as secrets_mod
from .http_util import raise_for_status, request
from .meta import ClipMeta, compose_text
from .oauth_local import AuthCatcher

AUTHORIZE_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"
CREATOR_URL = "https://open.tiktokapis.com/v2/post/publish/creator_info/query/"
STATUS_URL = "https://open.tiktokapis.com/v2/post/publish/status/fetch/"
# video.publish is required for Direct Post; video.upload is the inbox/draft
# flow. user.info.basic is commonly bundled with Login Kit.
SCOPES = "user.info.basic,video.publish,video.upload"
DEFAULT_REDIRECT = "http://127.0.0.1:8765/callback/"


def _chunk_plan(size: int) -> tuple[int, int]:
    """Return (chunk_size, total_chunk_count) per the Media Transfer Guide."""
    min_chunk = 5 * 1024 * 1024
    max_chunk = 64 * 1024 * 1024
    if size < min_chunk:
        return size, 1
    if size <= max_chunk:
        return size, 1
    chunk = 64 * 1024 * 1024
    # total_chunk_count should be floor(video_size / chunk_size). The last
    # chunk may exceed chunk_size (up to 128 MB) to hold the remainder.
    count = size // chunk
    remainder = size % chunk
    if remainder:
        # If remainder < 5 MB, official examples merge it into the last full chunk.
        if remainder < min_chunk:
            # Need at least 2 full-size chunks to merge into? If only one
            # planned chunk, just use one whole-file upload? size > 64MB so
            # count >= 1. Merging remainder into last chunk: count stays
            # floor(size/chunk) and last chunk is chunk+remainder, which must
            # be <= 128 MB. chunk (64) + remainder (<5) < 128. Good.
            count = max(count, 1)
        else:
            count += 1
    return chunk, count


def planned_request(video: Path, meta: ClipMeta, *, audited: bool | None = None) -> dict[str, Any]:
    payload = compose_text(meta.tiktok, "tiktok")
    size = video.stat().st_size if video.is_file() else 0
    chunk_size, total = _chunk_plan(size) if size else (0, 0)
    if audited is None:
        try:
            audited = secrets_mod.tiktok_app_is_audited()
        except Exception:  # noqa: BLE001
            audited = False
    privacy = "PUBLIC_TO_EVERYONE" if audited else "SELF_ONLY"
    notes = [
        "Direct Post init: POST /v2/post/publish/video/init/ with source=FILE_UPLOAD, then PUT chunks to upload_url.",
        "creator_info/query is called first so privacy_level matches a value the account allows.",
        "The Content Posting API does not document a way to set cover text or to post the first comment; those are printed for the host to apply in the TikTok app if needed.",
    ]
    if not audited:
        notes.append(
            "This app is not marked audited, so privacy_level will be SELF_ONLY. "
            "Unaudited clients can only post privately, and only to private accounts "
            "(TikTok Content Sharing Guidelines / Direct Post reference). Set "
            '"audited": true in tiktok-client.json after TikTok completes the audit.'
        )
    cover_ms = 1000
    return {
        "platform": "tiktok",
        "endpoint": INIT_URL,
        "video": str(video),
        "body": {
            "post_info": {
                "title": payload["caption"],
                "privacy_level": privacy,
                "disable_duet": False,
                "disable_comment": False,
                "disable_stitch": False,
                "video_cover_timestamp_ms": cover_ms,
            },
            "source_info": {
                "source": "FILE_UPLOAD",
                "video_size": size,
                "chunk_size": chunk_size,
                "total_chunk_count": total,
            },
        },
        "cover_text": payload["cover_text"],
        "first_comment": payload["first_comment"],
        "audited": audited,
        "notes": notes,
    }


def _pkce() -> tuple[str, str]:
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"
    verifier = "".join(pysecrets.choice(alphabet) for _ in range(64))
    # TikTok desktop docs: hex encoding of SHA256(code_verifier), method S256.
    challenge = hashlib.sha256(verifier.encode("utf-8")).hexdigest()
    return verifier, challenge


def run_auth(redirect_uri: str | None = None, port: int | None = None) -> Path:
    client = secrets_mod.require_client("tiktok")
    # Desktop Login Kit allows http://127.0.0.1:PORT/callback/ and wildcard ports.
    if redirect_uri:
        uri = redirect_uri
        parsed = urllib.parse.urlparse(uri)
        listen_port = parsed.port or port or 8765
    else:
        listen_port = port or 8765
        uri = f"http://127.0.0.1:{listen_port}/callback/"
    verifier, challenge = _pkce()
    state = pysecrets.token_urlsafe(24)
    catcher = AuthCatcher(port=listen_port, path="/callback/")
    # If the registered URI used a wildcard port, still listen on listen_port
    # and send that exact URI in the authorize request.
    params = {
        "client_key": client["client_key"],
        "response_type": "code",
        "scope": os.environ.get("TIKTOK_SCOPES", SCOPES),
        "redirect_uri": uri,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    url = AUTHORIZE_URL + "?" + urllib.parse.urlencode(params)
    print("Register this exact Redirect URI on the Login Kit Desktop settings if you have not already:")
    print(f"  {uri}")
    print("  (Wildcard form also allowed: http://127.0.0.1:*/callback/)")
    catcher.start()
    print("Open this URL in a browser and approve access:")
    print(f"  {url}")
    try:
        webbrowser.open(url)
    except Exception:  # noqa: BLE001
        pass
    query = catcher.wait()
    returned_state = (query.get("state") or [""])[0]
    if returned_state != state:
        raise RuntimeError("OAuth state mismatch; aborting.")
    code = (query.get("code") or [""])[0]
    if not code:
        raise RuntimeError(f"No authorization code in the redirect: {query}")
    status, _, parsed = request(
        "POST",
        TOKEN_URL,
        form={
            "client_key": client["client_key"],
            "client_secret": client["client_secret"],
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": uri,
            "code_verifier": verifier,
        },
    )
    raise_for_status(status, parsed, TOKEN_URL)
    if not isinstance(parsed, dict) or not parsed.get("access_token"):
        raise RuntimeError(f"TikTok token response was not a token: {parsed}")
    parsed["redirect_uri"] = uri
    path = secrets_mod.save_token("tiktok", parsed)
    print(f"Saved TikTok refresh token to {path} (mode 600).")
    print(f"open_id={parsed.get('open_id')} scope={parsed.get('scope')}")
    print("Access tokens last about 2 hours; refresh tokens about 180 days and rotate on each refresh.")
    return path


def _store_token(data: dict[str, Any]) -> dict[str, Any]:
    secrets_mod.save_token("tiktok", data)
    return data


def _refresh(token: dict[str, Any]) -> dict[str, Any]:
    client = secrets_mod.require_client("tiktok")
    refresh = token.get("refresh_token")
    if not refresh:
        raise SystemExit("TikTok token is missing refresh_token. Run: python auth.py tiktok")
    status, _, parsed = request(
        "POST",
        TOKEN_URL,
        form={
            "client_key": client["client_key"],
            "client_secret": client["client_secret"],
            "grant_type": "refresh_token",
            "refresh_token": refresh,
        },
    )
    raise_for_status(status, parsed, TOKEN_URL)
    if not isinstance(parsed, dict) or not parsed.get("access_token"):
        raise RuntimeError(f"TikTok refresh failed: {parsed}")
    # Refresh token rotation: always replace the stored refresh_token.
    merged = dict(token)
    merged.update(parsed)
    return _store_token(merged)


def _access_token() -> str:
    token = secrets_mod.load_token("tiktok")
    # expires_in is seconds from issuance; we may not have issued_at. Refresh
    # proactively whenever a previous expiry is close, otherwise refresh on 401.
    expires_at = token.get("expires_at")
    now = int(time.time())
    if expires_at and now >= int(expires_at) - 60:
        token = _refresh(token)
    elif not token.get("access_token"):
        token = _refresh(token)
    else:
        # Stamp expires_at if the file came straight from the token endpoint.
        if "expires_in" in token and "expires_at" not in token:
            token["expires_at"] = now + int(token["expires_in"])
            _store_token(token)
    return str(token["access_token"])


def _auth_headers(access: str | None = None) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {access or _access_token()}",
        "Content-Type": "application/json; charset=UTF-8",
    }


def _call(method: str, url: str, **kwargs: Any) -> Any:
    access = _access_token()
    headers = dict(kwargs.pop("headers", {}) or {})
    headers.update(_auth_headers(access))
    status, _, parsed = request(method, url, headers=headers, **kwargs)
    if status == 401:
        token = _refresh(secrets_mod.load_token("tiktok"))
        headers = _auth_headers(str(token["access_token"]))
        headers.update(kwargs.get("headers") or {})
        status, _, parsed = request(method, url, headers=headers, **kwargs)
    raise_for_status(status, parsed, url)
    if isinstance(parsed, dict) and isinstance(parsed.get("error"), dict):
        code = parsed["error"].get("code")
        if code and code != "ok":
            raise RuntimeError(f"TikTok API error from {url}: {parsed}")
    return parsed


def query_creator() -> dict[str, Any]:
    parsed = _call("POST", CREATOR_URL, json_body={})
    return parsed.get("data") or parsed


def post_video(video: Path, meta: ClipMeta) -> dict[str, Any]:
    planned = planned_request(video, meta)
    body = planned["body"]
    try:
        creator = query_creator()
    except Exception as exc:  # noqa: BLE001
        print(f"Warning: creator_info/query failed ({exc}); continuing with planned privacy_level.", file=sys.stderr)
        creator = {}
    allowed = creator.get("privacy_level_options") or []
    privacy = body["post_info"]["privacy_level"]
    if allowed and privacy not in allowed:
        if "SELF_ONLY" in allowed:
            print(f"privacy_level {privacy} is not allowed; falling back to SELF_ONLY.")
            body["post_info"]["privacy_level"] = "SELF_ONLY"
        else:
            raise RuntimeError(
                f"privacy_level {privacy} is not in creator privacy_level_options {allowed}"
            )
    max_dur = creator.get("max_video_post_duration_sec")
    print(f"TikTok creator_info: privacy options={allowed or 'n/a'} max_duration={max_dur}")

    parsed = _call("POST", INIT_URL, json_body=body)
    data = parsed.get("data") or {}
    publish_id = data.get("publish_id")
    upload_url = data.get("upload_url")
    if not publish_id or not upload_url:
        raise RuntimeError(f"TikTok init did not return publish_id/upload_url: {parsed}")

    size = video.stat().st_size
    chunk_size = body["source_info"]["chunk_size"]
    total = body["source_info"]["total_chunk_count"]
    with video.open("rb") as handle:
        sent = 0
        for index in range(total):
            if index == total - 1:
                chunk = handle.read()  # remainder, may be > chunk_size
            else:
                chunk = handle.read(chunk_size)
            start = sent
            end = sent + len(chunk) - 1
            sent += len(chunk)
            print(f"Uploading TikTok chunk {index + 1}/{total} (bytes {start}-{end}/{size})")
            status, _, resp = request(
                "PUT",
                upload_url,
                headers={
                    "Content-Type": "video/mp4",
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {start}-{end}/{size}",
                },
                data=chunk,
                timeout=300,
            )
            if index < total - 1 and status not in {200, 201, 206}:
                raise RuntimeError(f"TikTok chunk upload failed ({status}): {resp}")
            if index == total - 1 and status not in {200, 201}:
                raise RuntimeError(f"TikTok final chunk failed ({status}): {resp}")

    # Public URL is not known until moderation finishes; status fetch may later
    # return publicaly_available_post_id (TikTok's spelling).
    return {
        "platform": "tiktok",
        "post_id": publish_id,
        "url": "",
        "raw": {"init": parsed, "creator": creator},
        "notes": [
            "publish_id is the handle for status checks. A public post URL appears only after PUBLISH_COMPLETE and moderation, and only for public posts (SELF_ONLY posts do not get publicaly_available_post_id).",
        ],
    }


def fetch_status(publish_id: str) -> dict[str, Any]:
    parsed = _call("POST", STATUS_URL, json_body={"publish_id": publish_id})
    data = parsed.get("data") or {}
    status = data.get("status")
    fail_reason = data.get("fail_reason")
    # Official field name is misspelled this way.
    public_ids = data.get("publicaly_available_post_id") or data.get("publicly_available_post_id") or []
    url = ""
    if public_ids:
        first = public_ids[0] if isinstance(public_ids, list) else public_ids
        url = f"https://www.tiktok.com/@/video/{first}"
    notes = [f"Publish status is {status}."]
    if fail_reason:
        notes.append(f"fail_reason={fail_reason}")
    if status == "PUBLISH_COMPLETE" and not public_ids:
        notes.append(
            "PUBLISH_COMPLETE but no publicaly_available_post_id. "
            "That is expected for SELF_ONLY / private posts, or while moderation is still running. "
            "TikTok's status API does not expose an age-gate or 'limited reach' field."
        )
    if not public_ids:
        notes.append("No public post id yet; TikTok only returns one after public moderation.")
    return {
        "platform": "tiktok",
        "id": publish_id,
        "found": True,
        "url": url,
        "flags": {
            "status": status,
            "fail_reason": fail_reason,
            "publicaly_available_post_id": public_ids,
            "uploaded_bytes": data.get("uploaded_bytes"),
        },
        "summary": " ".join(notes),
        "raw": parsed,
    }
