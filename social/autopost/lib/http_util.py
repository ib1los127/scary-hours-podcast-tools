"""Small HTTP helpers so live posting can use requests when installed."""

from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def request(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    json_body: Any = None,
    form: dict[str, str] | None = None,
    data: bytes | None = None,
    timeout: int = 120,
) -> tuple[int, dict[str, str], Any]:
    """Return (status, headers, parsed JSON or bytes)."""
    payload = data
    hdrs = dict(headers or {})
    if json_body is not None:
        payload = json.dumps(json_body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json; charset=UTF-8")
    elif form is not None:
        payload = urlencode(form).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/x-www-form-urlencoded")
    req = Request(url, data=payload, headers=hdrs, method=method.upper())
    try:
        with urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            status = resp.status
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
    except HTTPError as exc:
        raw = exc.read() or b""
        status = exc.code
        resp_headers = {k.lower(): v for k, v in (exc.headers.items() if exc.headers else [])}
    except URLError as exc:
        raise RuntimeError(f"HTTP {method} {url} failed: {exc}") from exc

    parsed: Any = raw
    ctype = resp_headers.get("content-type", "")
    if raw and ("json" in ctype or raw[:1] in {b"{", b"["}):
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            parsed = raw
    elif raw:
        try:
            parsed = raw.decode("utf-8")
        except UnicodeDecodeError:
            parsed = raw
    else:
        parsed = {} if "json" in ctype else b""
    return status, resp_headers, parsed


def raise_for_status(status: int, parsed: Any, url: str) -> None:
    if 200 <= status < 300:
        return
    raise RuntimeError(f"HTTP {status} from {url}: {parsed}")
