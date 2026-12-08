"""`celian web` (lot 8): the local server of the web version.

Each test starts the server on port 0 of the loopback, in a thread, and talks
to it with http.client. The server answers only a request whose Host is
`127.0.0.1:<port>` or `localhost:<port>` (DNS rebinding), and an `/api` call
only with the token of the launch in the header `X-Celian-Token`. It serves the
three files of its list and nothing else, refuses a body over its bound, and
sends no CORS header. The path of the plugin runs through it: the questions,
the answers, the spec, the generation into a temporary folder and the ADR,
with the fixture blueprint of the generate tests.
"""

from __future__ import annotations

import http.client
import json
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from adr_testing import adr_check
from celian import cli, project_check, web_api, web_server
from celian.project_check import Outcome
from celian_catalog_testing import REAL_CATALOG
from generate_testing import make_blueprint

pytestmark = pytest.mark.usefixtures("isolated_environment")

WORKDIR = "atelier-web"
REPOSITORY = "octo/atelier-web"
TIMEOUT = 120


@dataclass(frozen=True)
class Page:
    server: web_server.WebServer
    workdir: Path

    @property
    def port(self) -> int:
        return self.server.port


@dataclass(frozen=True)
class Answer:
    status: int
    headers: dict[str, str]
    data: Any


@pytest.fixture
def page(tmp_path: Path) -> Iterator[Page]:
    workdir = tmp_path / WORKDIR
    workdir.mkdir()
    blueprint = make_blueprint(tmp_path)
    settings = web_api.Settings(workdir=workdir, catalog=REAL_CATALOG, blueprint=blueprint.path)
    server = web_server.WebServer(web_api.Api(settings))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield Page(server, workdir)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(TIMEOUT)


def call(
    page: Page,
    method: str,
    path: str,
    body: Any = None,
    *,
    token: str | None = "",
    host: str | None = None,
    raw: bytes | None = None,
) -> Answer:
    """One request; token "" sends the right token, None sends none."""
    headers = {"Host": host or f"127.0.0.1:{page.port}"}
    if token is not None:
        headers["X-Celian-Token"] = token or page.server.token
    payload = raw
    if payload is None and body is not None:
        payload = json.dumps(body).encode("utf-8")
    if payload is not None:
        headers["Content-Type"] = "application/json"
    connection = http.client.HTTPConnection("127.0.0.1", page.port, timeout=TIMEOUT)
    try:
        connection.request(method, path, body=payload, headers=headers)
        response = connection.getresponse()
        content = response.read()
        found = {key.lower(): value for key, value in response.getheaders()}
    finally:
        connection.close()
    is_json = found.get("content-type", "").startswith("application/json")
    return Answer(response.status, found, json.loads(content) if is_json else content)


def answer_everything(page: Page) -> dict[str, Any]:
    """Answer each question with its default, as the plugin does, the repository typed."""
    data = call(page, "GET", "/api/interview").data
    for _ in range(30):
        pending = [one for one in data["questions"] if not one["answered"]]
        if not pending:
            return data
        question = pending[0]
        value = REPOSITORY if question["id"] == "repository" else question["default"]
        if isinstance(value, list):
            value = ", ".join(value)
        reply = call(page, "POST", "/api/answer", {"id": question["id"], "value": value})
        assert reply.status == 200, reply.data
        data = reply.data
    raise AssertionError("the interview does not end")


def test_the_server_listens_on_the_loopback_with_the_token_in_the_fragment(page: Page) -> None:
    url = page.server.url

    assert page.server.server_address[0] == "127.0.0.1"
    assert url.startswith(f"http://127.0.0.1:{page.port}/#token=")
    assert url.endswith(page.server.token)
    assert "?" not in url
    assert len(page.server.token) >= 43


@pytest.mark.parametrize("token", [None, "wrong-token"])
def test_an_api_call_without_the_token_is_refused(page: Page, token: str | None) -> None:
    reply = call(page, "GET", "/api/interview", token=token)

    assert reply.status in {401, 403}


def test_the_token_in_the_query_string_is_not_enough(page: Page) -> None:
    reply = call(page, "GET", f"/api/interview?token={page.server.token}", token=None)

    assert reply.status in {401, 403}


@pytest.mark.parametrize("path", ["/", "/api/interview"])
@pytest.mark.parametrize("host", ["attacker.example:{port}", "127.0.0.1", "localhost:1"])
def test_a_foreign_host_is_refused(page: Page, path: str, host: str) -> None:
    reply = call(page, "GET", path, host=host.format(port=page.port))

    assert reply.status == 403


def test_localhost_with_the_port_is_a_known_host(page: Page) -> None:
    reply = call(page, "GET", "/api/interview", host=f"localhost:{page.port}")

    assert reply.status == 200


@pytest.mark.parametrize(
    "path",
    [
        "/README.md",
        "/recommendations.yaml",
        "/index.html/../app.js",
        "/../catalog/database.yaml",
        "/%2e%2e/catalog/database.yaml",
        "/app.js?x=1/../../catalog",
    ],
)
def test_a_path_outside_the_list_is_not_served(page: Page, path: str) -> None:
    reply = call(page, "GET", path, token=None)

    assert reply.status == 404


@pytest.mark.parametrize(
    ("path", "kind"),
    [("/", "text/html"), ("/app.js", "text/javascript"), ("/style.css", "text/css")],
)
def test_the_three_files_of_the_list_are_served(page: Page, path: str, kind: str) -> None:
    reply = call(page, "GET", path, token=None)

    assert reply.status == 200
    assert reply.headers["content-type"].startswith(kind)


def test_every_response_carries_the_security_headers_and_no_cors(page: Page) -> None:
    for reply in (
        call(page, "GET", "/", token=None),
        call(page, "GET", "/api/interview", token=None),
        call(page, "GET", "/nothing", token=None),
    ):
        csp = reply.headers["content-security-policy"]
        assert "default-src 'self'" in csp
        assert reply.headers["x-content-type-options"] == "nosniff"
        assert reply.headers["x-frame-options"] == "DENY"
        assert not [key for key in reply.headers if key.startswith("access-control-")]


def test_a_body_over_the_bound_is_refused(page: Page) -> None:
    too_big = b'{"id": "project-name", "value": "' + b"a" * web_server.MAX_BODY + b'"}'

    reply = call(page, "POST", "/api/answer", raw=too_big)

    assert reply.status == 413


def test_a_body_that_is_not_a_json_object_is_refused(page: Page) -> None:
    reply = call(page, "POST", "/api/answer", raw=b"[1, 2]")

    assert reply.status == 400


def test_a_refused_answer_says_the_rule_of_its_field(page: Page) -> None:
    reply = call(page, "POST", "/api/answer", {"id": "project-name", "value": "Pas Valide"})

    assert reply.status == 422
    assert reply.data["field"] == "project-name"
    assert "3 à 40 caractères" in reply.data["error"]


def test_the_full_path_questions_answers_validate_generate_and_adr(
    page: Page, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    destination = tmp_path / "out"

    answered = answer_everything(page)
    spec = call(page, "POST", "/api/validate", {})
    generated = call(page, "POST", "/api/generate", {"destination": str(destination)})
    adr = call(page, "POST", "/api/adr", {})

    assert answered["progress"]["answered"] == answered["progress"]["total"] == 8
    assert spec.status == 200, spec.data
    assert (page.workdir / "celian-spec.yaml").is_file()
    assert REPOSITORY in spec.data["spec"]
    assert generated.status == 200, generated.data
    assert (destination / "celian.lock.yaml").is_file()
    assert adr.status == 200, adr.data
    assert len(adr.data["files"]) == 6
    assert adr_check(capsys, destination).code == 0


def test_a_recommended_choice_and_its_reasons_come_with_the_question(page: Page) -> None:
    targets = call(page, "GET", "/api/interview").data["questions"][0]

    assert targets["id"] == "targets"
    assert targets["recommended"]["choice"] == "local-and-gcp"
    assert targets["recommended"]["reason"]
    assert all(choice["why"] for choice in targets["choices"])


def test_generate_refuses_a_destination_that_is_not_absolute(page: Page) -> None:
    answer_everything(page)
    assert call(page, "POST", "/api/validate", {}).status == 200

    reply = call(page, "POST", "/api/generate", {"destination": "relative/out"})

    assert reply.status == 422
    assert not (page.workdir / "relative").exists()


def test_the_check_runs_in_the_background_and_its_install_line_passes_as_is(
    page: Page, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    release = threading.Event()
    report = {"status": "env", "checks": [{"name": "static", "install": "bash x.sh /d tofu"}]}

    def fake_check(project: Path) -> Outcome:
        release.wait(TIMEOUT)
        return Outcome(2, report)

    monkeypatch.setattr(project_check, "check_project", fake_check)
    page.server.api.project = tmp_path

    started = call(page, "POST", "/api/check", {})
    running = call(page, "GET", "/api/check")
    release.set()
    for _ in range(100):
        done = call(page, "GET", "/api/check")
        if done.data["status"] == "done":
            break
        threading.Event().wait(0.05)

    assert started.status == 202
    assert running.data["status"] == "running"
    assert done.data == {"status": "done", "code": 2, "report": report}


def test_the_web_command_starts_the_server_of_the_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen: list[Path] = []
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(web_server, "serve", lambda workdir: seen.append(workdir) or 0)

    assert cli.main(["web"]) == 0
    assert seen == [tmp_path.resolve()]
