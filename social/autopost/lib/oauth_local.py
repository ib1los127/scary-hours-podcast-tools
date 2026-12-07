"""Tiny local HTTP server used to catch an OAuth redirect on loopback."""

from __future__ import annotations

import http.server
import socket
import threading
import urllib.parse
from dataclasses import dataclass, field


CALLBACK_PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>Autopost auth</title></head>
<body style="font-family:sans-serif;max-width:36rem;margin:3rem auto;line-height:1.4">
<h1>You can close this tab</h1>
<p>Authorization finished. Return to the terminal running <code>auth.py</code>.</p>
</body></html>
"""


@dataclass
class AuthCatcher:
    port: int
    path: str = "/callback/"
    query: dict[str, list[str]] = field(default_factory=dict)
    error: str = ""
    _event: threading.Event = field(default_factory=threading.Event)
    _httpd: http.server.HTTPServer | None = None

    @property
    def redirect_uri(self) -> str:
        base = self.path if self.path.endswith("/") else self.path + "/"
        if not base.startswith("/"):
            base = "/" + base
        return f"http://127.0.0.1:{self.port}{base}"

    def start(self) -> None:
        catcher = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                parsed = urllib.parse.urlparse(self.path)
                # Accept /callback and /callback/ and anything under the path.
                if parsed.path.rstrip("/") != catcher.path.rstrip("/"):
                    self.send_response(404)
                    self.end_headers()
                    return
                catcher.query = urllib.parse.parse_qs(parsed.query)
                if catcher.query.get("error"):
                    catcher.error = catcher.query.get("error_description") or catcher.query.get("error") or ["error"]
                    catcher.error = catcher.error[0] if isinstance(catcher.error, list) else str(catcher.error)
                body = CALLBACK_PAGE.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                catcher._event.set()

            def log_message(self, format: str, *args: object) -> None:  # noqa: A003
                return

        self._httpd = http.server.HTTPServer(("127.0.0.1", self.port), Handler)
        thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        thread.start()

    def wait(self, timeout: float = 600) -> dict[str, list[str]]:
        ok = self._event.wait(timeout)
        self.stop()
        if not ok:
            raise TimeoutError("Timed out waiting for the OAuth redirect.")
        if self.error:
            raise RuntimeError(f"Authorization failed: {self.error}")
        return self.query

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])
