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
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest
from adr_testing import QUESTIONS, adr_check
from celian import cli, project_check, web_api, web_server
from celian.project_check import Outcome
from celian.questions import load_interview
from celian_catalog_testing import REAL_CATALOG
from generate_testing import make_blueprint

pytestmark = pytest.mark.usefixtures("isolated_environment")

WORKDIR = "atelier-web"
REPOSITORY = "octo/atelier-web"
TIMEOUT = 120
# The label of the choice local-and-gcp, whatever its wording in questions.yaml.
BOTH_LABEL = next(
    choice.label
    for question in load_interview(QUESTIONS).questions
    if question.id == "targets"
    for choice in question.choices
    if choice.id == "local-and-gcp"
)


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


def test_the_server_listens_on_the_loopback_with_a_one_time_code_in_the_fragment(
    page: Page,
) -> None:
    url = page.server.url

    assert page.server.server_address[0] == "127.0.0.1"
    assert url.startswith(f"http://127.0.0.1:{page.port}/#code=")
    assert page.server.token not in url
    assert "?" not in url
    assert len(page.server.token) >= 43


def test_the_code_of_the_address_gives_the_token_once(page: Page) -> None:
    # S46-1: the address reaches the arguments of the browser, so it holds a code
    # that a first exchange spends, never the token of the session.
    code = page.server.url.partition("#code=")[2]

    first = call(page, "POST", "/api/session", {"code": code}, token=None)
    second = call(page, "POST", "/api/session", {"code": code}, token=None)

    assert first.status == 200
    assert first.data == {"token": page.server.token}
    assert second.status == 403
    assert "token" not in second.data


@pytest.mark.parametrize("code", ["", "wrong-code", 42])
def test_a_wrong_code_gives_no_token(page: Page, code: object) -> None:
    reply = call(page, "POST", "/api/session", {"code": code}, token=None)

    assert reply.status == 403
    assert "token" not in reply.data


def test_an_options_request_carries_no_cors_header(page: Page) -> None:
    # S46-6: a page of another origin must never get a preflight that lets it in.
    reply = call(page, "OPTIONS", "/api/answer", token=None)

    assert reply.status >= 400
    assert not [key for key in reply.headers if key.startswith("access-control-")]


def test_a_length_in_digits_that_are_not_decimal_is_refused(page: Page) -> None:
    # S46-5: str.isdigit accepts a superscript two, which int() refuses.
    headers = {
        "Host": f"127.0.0.1:{page.port}",
        "X-Celian-Token": page.server.token,
        "Content-Type": "application/json",
        "Content-Length": "²",
    }
    connection = http.client.HTTPConnection("127.0.0.1", page.port, timeout=TIMEOUT)
    try:
        connection.putrequest("POST", "/api/answer", skip_host=True)
        for name, value in headers.items():
            connection.putheader(name, value.encode("latin-1"))
        connection.endheaders()
        status = connection.getresponse().status
    finally:
        connection.close()

    assert status == 411


def test_a_body_nested_too_deep_is_refused(page: Page) -> None:
    reply = call(page, "POST", "/api/answer", raw=b"[" * (web_server.MAX_BODY - 1))

    assert reply.status == 400


def test_a_silent_client_does_not_hold_a_thread_forever() -> None:
    assert 0 < web_server.Handler.timeout <= 60


def test_generate_waits_for_the_check_that_runs(page: Page, tmp_path: Path) -> None:
    # S46-3: a new project while a check runs would show its result for the new one.
    answer_everything(page)
    assert call(page, "POST", "/api/validate", {}).status == 200
    page.server.api.check = {"status": "running"}

    reply = call(page, "POST", "/api/generate", {"destination": str(tmp_path / "other")})

    assert reply.status == 409
    assert "vérifications" in reply.data["error"]
    assert not (tmp_path / "other").exists()


def test_the_browser_opens_beside_the_server_not_before_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # S46-2: a browser in text mode blocks the call that starts it.
    opened = threading.Event()
    threads: list[threading.Thread] = []

    def open_page(url: str) -> bool:
        threads.append(threading.current_thread())
        opened.set()
        return True

    def serve_forever(self: web_server.WebServer, poll_interval: float = 0.5) -> None:
        opened.wait(TIMEOUT)
        raise KeyboardInterrupt

    monkeypatch.setattr(web_server.WebServer, "serve_forever", serve_forever)

    assert web_server.serve(tmp_path, open_page=open_page) == 0
    assert threads and threads[0] is not threading.main_thread()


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
    seen: list[tuple[Path, str | None]] = []
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        web_server, "serve", lambda workdir, github_account=None: seen.append((workdir, github_account)) or 0
    )

    assert cli.main(["web"]) == 0
    assert cli.main(["web", "--github-account", "Endikk"]) == 0
    assert seen == [(tmp_path.resolve(), None), (tmp_path.resolve(), "Endikk")]


@pytest.mark.parametrize("account", ["a/b", "-Endikk", "End--ikk", "a" * 40, ""])
def test_the_web_command_refuses_a_github_account_out_of_its_form(
    monkeypatch: pytest.MonkeyPatch, account: str
) -> None:
    # The account becomes the default of the repository and the owners: the
    # same rule as answers --github-account (S37-10).
    monkeypatch.setattr(web_server, "serve", lambda workdir, github_account=None: 0)
    with pytest.raises(SystemExit) as refused:
        cli.main(["web", "--github-account", account])
    assert refused.value.code == 2


def test_serve_gives_the_github_account_to_the_api(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    built: list[web_server.Api] = []

    class FakeServer:
        url = "http://127.0.0.1:1/"

        def __init__(self, api: web_server.Api) -> None:
            built.append(api)

        def serve_forever(self) -> None:
            raise KeyboardInterrupt

        def server_close(self) -> None:
            pass

    monkeypatch.setattr(web_server, "WebServer", FakeServer)
    assert web_server.serve(tmp_path, open_page=lambda url: True, github_account="Endikk") == 0
    assert built[0].settings.github_account == "Endikk"


def _with_account(page: Page, account: str | None = "Endikk") -> None:
    api = page.server.api
    api.settings = replace(api.settings, github_account=account)


def _question(page: Page, name: str) -> dict[str, Any]:
    data = call(page, "GET", "/api/interview").data
    return next(one for one in data["questions"] if one["id"] == name)


def _answer(page: Page, name: str, value: str) -> None:
    assert call(page, "POST", "/api/answer", {"id": name, "value": value}).status == 200


def test_a_free_question_comes_with_proposals_the_first_being_the_default_of_celian(
    page: Page,
) -> None:
    _with_account(page)
    _answer(page, "targets", "local-and-gcp")
    _answer(page, "project-name", "essai2")

    repository = _question(page, "repository")
    description = _question(page, "project-description")
    region = _question(page, "gcp-region")

    assert repository["proposals"][0] == {
        "value": "Endikk/essai2",
        "label": "Endikk/essai2",
        "note": None,
        "default": True,
    }
    assert description["proposals"][0]["value"] == "Application SaaS B2B essai2."
    assert any(BOTH_LABEL in one["value"] for one in description["proposals"])
    assert region["proposals"][0]["value"] == "europe-west9"
    assert all(one["note"] for one in region["proposals"])
    assert _question(page, "owners")["proposals"] != []


def test_a_choice_question_and_a_question_without_account_carry_no_proposals(page: Page) -> None:
    assert "proposals" not in _question(page, "targets")
    assert "proposals" not in _question(page, "repository")


def test_every_proposal_is_accepted_by_the_answer_route_as_a_typed_answer(page: Page) -> None:
    _with_account(page)
    _answer(page, "targets", "local-and-gcp")
    _answer(page, "project-name", "essai2")
    for name in ("project-description", "repository", "owners", "gcp-project-id", "gcp-region"):
        for proposal in _question(page, name)["proposals"]:
            reply = call(page, "POST", "/api/answer", {"id": name, "value": proposal["value"]})
            assert reply.status == 200, (name, proposal, reply.data)


def test_a_broken_proposals_file_is_a_server_error_not_a_page_without_reason(
    page: Page, tmp_path: Path
) -> None:
    broken = tmp_path / "proposals.yaml"
    broken.write_text("version: 2\n", encoding="utf-8")
    api = page.server.api
    api.settings = replace(api.settings, proposals=broken)

    reply = call(page, "GET", "/api/interview")

    assert reply.status == 500
    assert "proposals" in reply.data["error"]
