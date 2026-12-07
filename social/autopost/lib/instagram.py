"""Instagram Graph API Reels publishing (Facebook Login + resumable rupload)."""

from __future__ import annotations

import os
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
from .paths import GRAPH_API_VERSION

GRAPH = f"https://graph.facebook.com/{GRAPH_API_VERSION}"
OAUTH_DIALOG = f"https://www.facebook.com/{GRAPH_API_VERSION}/dialog/oauth"
# Facebook Login for Business, required for rupload resumable sessions.
SCOPES = ",".join(
    [
        "instagram_basic",
        "instagram_content_publish",
        "pages_show_list",
        "pages_read_engagement",
        "instagram_manage_comments",
    ]
)


def planned_request(video: Path, meta: ClipMeta, public_url: str | None = None) -> dict[str, Any]:
    payload = compose_text(meta.instagram, "instagram")
    notes = [
        "Preferred path: POST /{ig-user-id}/media with media_type=REELS and upload_type=resumable, then POST the file to the returned rupload.facebook.com URI, poll status_code until FINISHED, then POST /{ig-user-id}/media_publish.",
        "Resumable upload is documented for apps that use Facebook Login for Business. The video does not need to be on a public server.",
        "Cover text is not a Graph API field. If a cover image URL is later added, it can be sent as cover_url. thumb_offset can pick a frame.",
        "A first comment is posted after publish if the token includes instagram_manage_comments; otherwise it is skipped.",
        "Official content_publishing_limit config.quota_total is currently 50 containers per 24 hours (quota_duration 86400).",
    ]
    if public_url:
        container = {
            "media_type": "REELS",
            "video_url": public_url,
            "caption": payload["caption"],
            "share_to_feed": True,
        }
        notes.insert(0, "This run would use the public video_url container path instead of rupload.")
    else:
        container = {
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": payload["caption"],
            "share_to_feed": True,
        }
    return {
        "platform": "instagram",
        "endpoint": f"{GRAPH}/{{ig-user-id}}/media then /media_publish",
        "video": str(video),
        "container": container,
        "cover_text": payload["cover_text"],
        "first_comment": payload["first_comment"],
        "notes": notes,
    }


def run_auth(redirect_uri: str | None = None, port: int | None = None) -> Path:
    client = secrets_mod.require_client("instagram")
    listen_port = port or 8766
    uri = redirect_uri or f"http://127.0.0.1:{listen_port}/callback/"
    # Facebook allows http://localhost / 127.0.0.1 for desktop/dev redirects.
    # Add this exact URI under Facebook Login > Settings > Valid OAuth Redirect URIs.
    params = {
        "client_id": client["app_id"],
        "redirect_uri": uri,
        "response_type": "code",
        "scope": os.environ.get("META_SCOPES", SCOPES),
    }
    url = OAUTH_DIALOG + "?" + urllib.parse.urlencode(params)
    print("Add this exact Redirect URI in the Meta app (Facebook Login for Business > Settings):")
    print(f"  {uri}")
    catcher = AuthCatcher(port=urllib.parse.urlparse(uri).port or listen_port, path="/callback/")
    catcher.start()
    print("Open this URL in a browser, log in as a person who can manage the Facebook Page linked to the Instagram professional account, and approve the permissions:")
    print(f"  {url}")
    try:
        webbrowser.open(url)
    except Exception:  # noqa: BLE001
        pass
    query = catcher.wait()
    code = (query.get("code") or [""])[0]
    if not code:
        raise RuntimeError(f"No authorization code in the redirect: {query}")

    status, _, short = request(
        "GET",
        f"{GRAPH}/oauth/access_token?"
        + urllib.parse.urlencode(
            {
                "client_id": client["app_id"],
                "client_secret": client["app_secret"],
                "redirect_uri": uri,
                "code": code,
            }
        ),
    )
    raise_for_status(status, short, "oauth/access_token")
    short_token = short.get("access_token") if isinstance(short, dict) else None
    if not short_token:
        raise RuntimeError(f"No short-lived token: {short}")

    status, _, long_lived = request(
        "GET",
        f"{GRAPH}/oauth/access_token?"
        + urllib.parse.urlencode(
            {
                "grant_type": "fb_exchange_token",
                "client_id": client["app_id"],
                "client_secret": client["app_secret"],
                "fb_exchange_token": short_token,
            }
        ),
    )
    raise_for_status(status, long_lived, "fb_exchange_token")
    user_token = (long_lived.get("access_token") if isinstance(long_lived, dict) else None) or short_token

    status, _, pages = request(
        "GET",
        f"{GRAPH}/me/accounts?"
        + urllib.parse.urlencode(
            {
                "fields": "name,id,access_token,instagram_business_account",
                "access_token": user_token,
            }
        ),
    )
    raise_for_status(status, pages, "me/accounts")
    page_list = (pages.get("data") if isinstance(pages, dict) else None) or []
    chosen = None
    wanted_page = os.environ.get("INSTAGRAM_PAGE_ID") or os.environ.get("FACEBOOK_PAGE_ID")
    wanted_ig = os.environ.get("INSTAGRAM_IG_USER_ID")
    for page in page_list:
        ig = page.get("instagram_business_account") or {}
        ig_id = ig.get("id") if isinstance(ig, dict) else None
        if wanted_ig and ig_id == wanted_ig:
            chosen = page
            break
        if wanted_page and page.get("id") == wanted_page:
            chosen = page
            break
        if ig_id and chosen is None:
            chosen = page
    if not chosen or not ((chosen.get("instagram_business_account") or {}).get("id")):
        names = [
            f"{p.get('name')} (page {p.get('id')}, ig={((p.get('instagram_business_account') or {}).get('id'))})"
            for p in page_list
        ]
        raise RuntimeError(
            "No Facebook Page with a linked Instagram professional account was found. "
            "Link the Instagram professional account to a Page, then rerun auth. "
            f"Pages visible to this token: {names or 'none'}"
        )
    ig_user_id = chosen["instagram_business_account"]["id"]
    token_data = {
        "user_access_token": user_token,
        "user_token_expires_in": long_lived.get("expires_in") if isinstance(long_lived, dict) else None,
        "page_id": chosen.get("id"),
        "page_name": chosen.get("name"),
        "page_access_token": chosen.get("access_token"),
        "ig_user_id": ig_user_id,
        "access_token": chosen.get("access_token"),  # used for publishing
        "redirect_uri": uri,
    }
    path = secrets_mod.save_token("instagram", token_data)
    print(f"Saved Instagram/Page token to {path} (mode 600).")
    print(f"Page id={token_data['page_id']}  IG user id={ig_user_id}")
    print("Publishing uses the Page access token. Re-run auth.py instagram if it is later invalidated.")
    return path


def _token() -> dict[str, Any]:
    data = secrets_mod.load_token("instagram")
    if not data.get("access_token") or not data.get("ig_user_id"):
        raise SystemExit("Instagram token is missing access_token or ig_user_id. Run: python auth.py instagram")
    return data


def _get(url: str, params: dict[str, Any]) -> Any:
    token = params.get("access_token")
    qs = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    sep = "&" if "?" in url else "?"
    status, _, parsed = request("GET", f"{url}{sep}{qs}" if qs else url)
    if status == 401:
        raise SystemExit(f"Instagram token was rejected (HTTP 401). Run: python auth.py instagram\n{parsed}")
    raise_for_status(status, parsed, url)
    return parsed


def _post(url: str, params: dict[str, Any] | None = None, **kwargs: Any) -> Any:
    params = dict(params or {})
    # Prefer form/query body for Graph POST.
    status, _, parsed = request("POST", url, form={k: str(v) for k, v in params.items()} if params else None, **kwargs)
    raise_for_status(status, parsed, url)
    return parsed


def post_video(video: Path, meta: ClipMeta, public_url: str | None = None) -> dict[str, Any]:
    planned = planned_request(video, meta, public_url=public_url)
    creds = _token()
    ig = creds["ig_user_id"]
    access = creds["access_token"]
    container_fields = dict(planned["container"])
    container_fields["access_token"] = access
    created = _post(f"{GRAPH}/{ig}/media", container_fields)
    if not isinstance(created, dict) or not created.get("id"):
        raise RuntimeError(f"Failed to create IG media container: {created}")
    container_id = created["id"]
    upload_uri = created.get("uri")

    if public_url:
        print(f"Created Reels container {container_id} from video_url.")
    else:
        if not upload_uri:
            upload_uri = f"https://rupload.facebook.com/ig-api-upload/{GRAPH_API_VERSION}/{container_id}"
        size = video.stat().st_size
        print(f"Uploading {size} bytes to {upload_uri}")
        with video.open("rb") as handle:
            data = handle.read()
        status, _, parsed = request(
            "POST",
            upload_uri,
            headers={
                "Authorization": f"OAuth {access}",
                "offset": "0",
                "file_size": str(size),
                "Content-Type": "application/octet-stream",
            },
            data=data,
            timeout=600,
        )
        if status >= 300:
            raise RuntimeError(f"rupload failed ({status}): {parsed}")
        print("rupload finished; polling container status.")

    status_code = None
    status_payload: Any = None
    for attempt in range(15):
        status_payload = _get(f"{GRAPH}/{container_id}", {"fields": "status_code,status", "access_token": access})
        status_code = (status_payload or {}).get("status_code")
        print(f"Container {container_id} status_code={status_code}")
        if status_code == "FINISHED":
            break
        if status_code in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Container {container_id} ended with {status_code}: {status_payload}")
        time.sleep(20 if attempt else 5)
    else:
        raise RuntimeError(
            f"Container {container_id} did not reach FINISHED after polling: {status_payload}"
        )

    published = _post(
        f"{GRAPH}/{ig}/media_publish",
        {"creation_id": container_id, "access_token": access},
    )
    media_id = (published or {}).get("id") if isinstance(published, dict) else None
    if not media_id:
        raise RuntimeError(f"media_publish did not return an id: {published}")

    permalink = ""
    try:
        info = _get(f"{GRAPH}/{media_id}", {"fields": "id,permalink,media_type,timestamp", "access_token": access})
        permalink = (info or {}).get("permalink") or ""
    except Exception as exc:  # noqa: BLE001
        print(f"Published but could not read permalink: {exc}", file=sys.stderr)
        info = {}

    comment_id = None
    first = planned["first_comment"]
    if first:
        try:
            comment = _post(
                f"{GRAPH}/{media_id}/comments",
                {"message": first, "access_token": access},
            )
            comment_id = (comment or {}).get("id")
            print(f"Posted first comment ({comment_id}).")
        except Exception as exc:  # noqa: BLE001
            print(f"Published the Reel, but could not post the first comment: {exc}", file=sys.stderr)

    return {
        "platform": "instagram",
        "post_id": media_id,
        "url": permalink,
        "raw": {
            "container_id": container_id,
            "container_status": status_payload,
            "publish": published,
            "media": info,
            "comment_id": comment_id,
        },
    }


def fetch_status(object_id: str) -> dict[str, Any]:
    creds = _token()
    access = creds["access_token"]
    # Could be a container or a published media id.
    fields = "id,status_code,status,permalink,media_type,caption,timestamp,is_comment_enabled"
    try:
        info = _get(f"{GRAPH}/{object_id}", {"fields": fields, "access_token": access})
    except Exception as exc:
        return {
            "platform": "instagram",
            "id": object_id,
            "found": False,
            "summary": f"Could not read {object_id}: {exc}",
            "raw": {},
        }
    status_code = info.get("status_code")
    notes = []
    if status_code:
        notes.append(f"status_code={status_code}.")
        if status_code == "ERROR":
            notes.append("The container failed to complete publishing.")
        if status_code == "EXPIRED":
            notes.append("The container expired (unpublished within 24 hours).")
        if status_code == "IN_PROGRESS":
            notes.append("The container is still processing.")
    if info.get("permalink"):
        notes.append(f"permalink={info.get('permalink')}")
    if info.get("media_type"):
        notes.append(f"media_type={info.get('media_type')}")
    # Organic Graph media objects do not expose an age-gate or 'limited reach' field.
    notes.append(
        "The Instagram Graph API does not document a restriction, age-gate or limited-reach field on organic media; this is everything the status endpoint returned."
    )
    usage = None
    try:
        usage = _get(
            f"{GRAPH}/{creds['ig_user_id']}/content_publishing_limit",
            {"fields": "quota_usage,config", "access_token": access},
        )
    except Exception as exc:  # noqa: BLE001
        notes.append(f"content_publishing_limit could not be read: {exc}")
    return {
        "platform": "instagram",
        "id": object_id,
        "found": True,
        "url": info.get("permalink") or "",
        "flags": {
            "status_code": status_code,
            "media_type": info.get("media_type"),
            "is_comment_enabled": info.get("is_comment_enabled"),
            "content_publishing_limit": usage,
        },
        "summary": " ".join(notes),
        "raw": {"object": info, "content_publishing_limit": usage},
    }
