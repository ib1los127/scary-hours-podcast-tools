#!/usr/bin/env python3
"""One-time OAuth for a platform. Stores the refresh token in secrets/ (mode 600).

  python auth.py youtube|tiktok|instagram

Client IDs and secrets are read from env vars or secrets/*.json — never hardcoded.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.paths import SECRETS_DIR  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=("youtube", "tiktok", "instagram"))
    parser.add_argument("--redirect-uri", help="Override the loopback redirect URI (must match the developer app).")
    parser.add_argument("--port", type=int, help="Loopback port for the temporary redirect server.")
    args = parser.parse_args(argv)

    SECRETS_DIR.mkdir(parents=True, exist_ok=True)
    from lib.secrets import require_client
    try:
        require_client(args.platform)
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        return 2
    try:
        if args.platform == "youtube":
            from lib.youtube import run_auth
            run_auth()
        elif args.platform == "tiktok":
            from lib.tiktok import run_auth
            run_auth(redirect_uri=args.redirect_uri, port=args.port)
        else:
            from lib.instagram import run_auth
            run_auth(redirect_uri=args.redirect_uri, port=args.port)
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
