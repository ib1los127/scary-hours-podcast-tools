"""Load client credentials and tokens from env vars or the secrets folder.

Client IDs and secrets are never hardcoded. Token files are written with
mode 0600.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .paths import SECRETS_DIR

ENV_CLIENT = {
    "youtube": {
        "client_file": "youtube-client.json",
        "token_file": "youtube-token.json",
        "id_vars": ("YOUTUBE_CLIENT_ID", "GOOGLE_CLIENT_ID"),
        "secret_vars": ("YOUTUBE_CLIENT_SECRET", "GOOGLE_CLIENT_SECRET"),
        "id_key": "client_id",
        "secret_key": "client_secret",
    },
    "tiktok": {
        "client_file": "tiktok-client.json",
        "token_file": "tiktok-token.json",
        "id_vars": ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_ID"),
        "secret_vars": ("TIKTOK_CLIENT_SECRET",),
        "id_key": "client_key",
        "secret_key": "client_secret",
    },
    "instagram": {
        "client_file": "meta-client.json",
        "token_file": "instagram-token.json",
        "id_vars": ("META_APP_ID", "FACEBOOK_APP_ID", "INSTAGRAM_APP_ID"),
        "secret_vars": ("META_APP_SECRET", "FACEBOOK_APP_SECRET", "INSTAGRAM_APP_SECRET"),
        "id_key": "app_id",
        "secret_key": "app_secret",
    },
}


def _first_env(names: tuple[str, ...]) -> str | None:
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    return None


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def client_path(platform: str) -> Path:
    return SECRETS_DIR / ENV_CLIENT[platform]["client_file"]


def token_path(platform: str) -> Path:
    return SECRETS_DIR / ENV_CLIENT[platform]["token_file"]


def load_client(platform: str) -> dict[str, Any]:
    """Return client credentials. Env vars override values in the secrets file."""
    if platform not in ENV_CLIENT:
        raise ValueError(f"Unknown platform: {platform}")
    spec = ENV_CLIENT[platform]
    data: dict[str, Any] = {}
    path = client_path(platform)
    if path.is_file():
        raw = _read_json(path)
        # Google downloads a Desktop client as {"installed": {...}}.
        if platform == "youtube" and "installed" in raw and isinstance(raw["installed"], dict):
            data.update(raw["installed"])
            data["_raw"] = raw
        elif platform == "youtube" and "web" in raw and isinstance(raw["web"], dict):
            data.update(raw["web"])
            data["_raw"] = raw
        else:
            data.update(raw)

    env_id = _first_env(spec["id_vars"])
    env_secret = _first_env(spec["secret_vars"])
    if env_id:
        data[spec["id_key"]] = env_id
        if platform == "youtube":
            data["client_id"] = env_id
    if env_secret:
        data[spec["secret_key"]] = env_secret
        if platform == "youtube":
            data["client_secret"] = env_secret

    # Normalise aliases.
    if platform == "tiktok":
        data["client_key"] = data.get("client_key") or data.get("client_id")
    if platform == "instagram":
        data["app_id"] = data.get("app_id") or data.get("client_id")

    return data


def require_client(platform: str) -> dict[str, Any]:
    data = load_client(platform)
    spec = ENV_CLIENT[platform]
    missing = [
        key
        for key in (spec["id_key"], spec["secret_key"])
        if not data.get(key)
    ]
    if missing:
        path = client_path(platform)
        env = ", ".join(spec["id_vars"] + spec["secret_vars"])
        raise FileNotFoundError(
            f"Missing {platform} credentials {missing}. Put them in {path} "
            f"or set {env}. Do not paste them in chat; use a secure form. "
            f"See SETUP.md."
        )
    return data


def load_token(platform: str) -> dict[str, Any]:
    path = token_path(platform)
    if not path.is_file():
        raise FileNotFoundError(
            f"No {platform} token at {path}. Run: python auth.py {platform}"
        )
    return _read_json(path)


def save_json_secure(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, sort_keys=True)
        handle.write("\n")
    os.chmod(tmp, 0o600)
    tmp.replace(path)
    os.chmod(path, 0o600)


def save_token(platform: str, data: dict[str, Any]) -> Path:
    path = token_path(platform)
    save_json_secure(path, data)
    return path


def save_client(platform: str, data: dict[str, Any]) -> Path:
    path = client_path(platform)
    save_json_secure(path, data)
    return path


def tiktok_app_is_audited(client: dict[str, Any] | None = None) -> bool:
    """Unaudited TikTok apps may only post SELF_ONLY / private."""
    flag = os.environ.get("TIKTOK_AUDITED", "").strip().lower()
    if flag in {"1", "true", "yes"}:
        return True
    if flag in {"0", "false", "no"}:
        return False
    data = client if client is not None else load_client("tiktok")
    return bool(data.get("audited"))
