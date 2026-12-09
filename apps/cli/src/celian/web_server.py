"""`celian web`: the page of CELIAN on the loopback of your machine (lot 8 of phase 5).

The server of the standard library, `http.server.ThreadingHTTPServer`, "uses
threads to handle requests", and the module "only implements basic security
checks" (<https://docs.python.org/3/library/http.server.html>, Python 3.15.2,
read on 2026-12-08). So this module adds its own, on every request:

- it listens on 127.0.0.1 only, on a free port that the system draws (port 0);
- the Host header must be `127.0.0.1:<port>` or `localhost:<port>`, or the
  answer is 403: a page of another site that a DNS rebinding points at the
  loopback sends its own name there;
- an `/api` call carries the token of the launch in `X-Celian-Token`, drawn by
  `secrets.token_urlsafe` and compared by `secrets.compare_digest`, "a
  constant-time compare" (<https://docs.python.org/3/library/secrets.html>,
  same version and date). The address of the page holds, in its fragment, a
  one-time code that `/api/session` trades once for the token: the address
  reaches the arguments of the browser, where another account of the machine can
  read it (S46-1);
- no CORS header, ever: a page of another origin cannot read an answer, nor
  send the token header without a preflight that the server refuses;
- a strict CSP (`default-src 'self'`), `nosniff` and `X-Frame-Options: DENY` on
  every answer, errors included;
- a body is JSON, of MAX_BODY bytes at most;
- the static files are the three of STATIC, read from apps/web/ by their name
  in that table: no part of the path of a request reaches the file system.

`webbrowser.open` "returns True if a browser was successfully launched, False
otherwise" (<https://docs.python.org/3/library/webbrowser.html>, same version
and date): the address is printed first, so it can be opened by hand.
"""

from __future__ import annotations

import json
import secrets
import threading
import webbrowser
from collections.abc import Callable, Mapping
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from celian.exitcodes import EXIT_OK
from celian.validate import REPO_ROOT
from celian.web_api import Api, Settings

LOOPBACK = "127.0.0.1"
HOST_NAMES = (LOOPBACK, "localhost")
WEB_ROOT = REPO_ROOT / "apps" / "web"
TOKEN_HEADER = "X-Celian-Token"
TOKEN_BYTES = 32
SESSION_PATH = "/api/session"
# A client that sends nothing frees its thread after this many seconds (S46-5).
REQUEST_TIMEOUT = 30
MAX_BODY = 16 * 1024
DRAINED = 4 * MAX_BODY
JSON_TYPE = "application/json"
STATIC: Mapping[str, tuple[str, str]] = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
SECURITY_HEADERS: Mapping[str, str] = {
    "Content-Security-Policy": (
        "default-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


class WebServer(ThreadingHTTPServer):
    """The server of one launch: its API, its token, the folder of its page."""

    daemon_threads = True

    def __init__(self, api: Api, web_root: Path = WEB_ROOT, port: int = 0) -> None:
        super().__init__((LOOPBACK, port), Handler)
        self.api = api
        self.web_root = web_root
        self.token = secrets.token_urlsafe(TOKEN_BYTES)
        self.code: str | None = secrets.token_urlsafe(TOKEN_BYTES)
        self.url = f"http://{LOOPBACK}:{self.port}/#code={self.code}"
        self.code_lock = threading.Lock()

    @property
    def port(self) -> int:
        return int(self.server_address[1])

    def spend_code(self, given: object) -> str | None:
        """The token, for the one-time code of the address; None otherwise.

        Any attempt spends the code, a wrong one included: no second guess. A page
        that lost it asks for a new launch of `celian web`.
        """
        with self.code_lock:
            code, self.code = self.code, None
        if code is None or not isinstance(given, str):
            return None
        return self.token if secrets.compare_digest(given.encode(), code.encode()) else None

    def known_host(self, host: str | None) -> bool:
        return host in {f"{name}:{self.port}" for name in HOST_NAMES}


class Handler(BaseHTTPRequestHandler):
    server: WebServer
    server_version = "celian"
    sys_version = ""
    timeout = REQUEST_TIMEOUT

    def do_GET(self) -> None:  # noqa: N802 (the name http.server calls)
        self._dispatch("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def end_headers(self) -> None:
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        super().end_headers()

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        """Silent: the terminal shows the address of the page, not each request."""

    def _dispatch(self, method: str) -> None:
        if not self.server.known_host(self.headers.get("Host")):
            self._json(403, {"error": "hôte refusé"})
            return
        path = self.path.partition("?")[0]
        if not path.startswith("/api/"):
            self._static(method, self.path)
            return
        if path == SESSION_PATH and method == "POST":
            self._session()
            return
        if not self._has_token():
            self._json(403, {"error": "jeton absent ou faux"})
            return
        body: Mapping[str, Any] | None = None
        if method == "POST":
            status, found = self._body()
            if status != 200:
                self._json(status, {"error": found})
                return
            body = found
        reply = self.server.api.handle(method, path, body)
        self._json(reply.status, reply.body)

    def _session(self) -> None:
        status, found = self._body()
        token = self.server.spend_code(found.get("code")) if status == 200 else None
        if token is None:
            self._json(403, {"error": "code absent, faux ou déjà servi : relancez celian web"})
            return
        self._json(200, {"token": token})

    def _has_token(self) -> bool:
        given = self.headers.get(TOKEN_HEADER, "")
        return secrets.compare_digest(given.encode("utf-8"), self.server.token.encode("utf-8"))

    def _body(self) -> tuple[int, Any]:
        """(200, the JSON object), or the status that refuses the body and why."""
        if not self.headers.get("Content-Type", "").startswith(JSON_TYPE):
            return 415, "le corps est du JSON"
        length = self.headers.get("Content-Length", "")
        # isdigit would let a superscript two through, which int() refuses (S46-5).
        if not (length.isascii() and length.isdecimal()):
            return 411, "Content-Length manque"
        if int(length) > MAX_BODY:
            # Read a little of it first: a socket closed on unread bytes may reset the
            # connection before the client reads the 413.
            self.rfile.read(min(int(length), DRAINED))
            return 413, f"le corps dépasse {MAX_BODY} octets"
        try:
            found = json.loads(self.rfile.read(int(length)) or b"{}")
        except (UnicodeDecodeError, ValueError, RecursionError):
            return 400, "le corps n'est pas du JSON"
        if not isinstance(found, dict):
            return 400, "le corps est un objet JSON"
        return 200, found

    def _static(self, method: str, path: str) -> None:
        known = STATIC.get(path)
        if method != "GET" or known is None:
            self._json(404, {"error": "introuvable"})
            return
        name, kind = known
        self._send(200, kind, (self.server.web_root / name).read_bytes())

    def _json(self, status: int, body: Mapping[str, Any]) -> None:
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self._send(status, f"{JSON_TYPE}; charset=utf-8", payload)

    def _send(self, status: int, kind: str, payload: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def serve(
    workdir: Path, open_page: Callable[[str], bool] = webbrowser.open, github_account: str | None = None
) -> int:
    """Serve the page for the interview of `workdir` until Ctrl+C."""
    server = WebServer(Api(Settings(workdir=workdir, github_account=github_account)))
    print(f"CELIAN web : {server.url}")
    print("Ouvrez cette adresse si le navigateur ne s'ouvre pas. Ctrl+C arrête le serveur.")
    # Beside the server: a browser in text mode blocks the call that starts it (S46-2).
    threading.Thread(target=open_page, args=(server.url,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("CELIAN web : arrêté.")
    finally:
        server.server_close()
    return EXIT_OK
