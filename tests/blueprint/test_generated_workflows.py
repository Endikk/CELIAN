"""The CI and the repository settings of the generated project (spec 002, T100; FR-020; S17; ADR-023).

Three renders carry the checks: a PC and GCP (`both-lite`), a PC alone
(`local-lite`) and GCP alone (`gcp-only`). What they hold:

- `e2e-lite` follows the local target. `gcp-on-kind` needs both targets,
  because E16 reads `local/kind/cluster.yaml` and the Gateway API CRDs of the
  local layer, and kind itself is installed from `local/scripts/lib/` (E13-7).
  It lives in a workflow of its own, away from the `id-token: write` of
  `gcp-plan.yml`.
- No workflow but `gcp-plan.yml` plans, applies or destroys, and none holds a
  cloud identity (principle X). Every action is pinned by a full commit SHA
  (S17, extended to the generated project).
- `scripts/github/apply-settings.sh` and `.github/rulesets/main.json` are in
  every render. The script passes `bash -n` and shellcheck, holds no token, and
  the README says when to run it. The ruleset asks for the review of the code
  owners and names, as required checks, only jobs that the render carries.
- A render for GCP alone has its own `scan-images` (spec 003, T039; E22-14):
  it builds the API and the front on the runner, pushes nothing, scans them
  and the lock file of the front with the policy and the exceptions of the
  project, keeps their SBOM 90 days, and its ruleset requires it. E16b-5:
  S18 and S26 of that render name nothing that the render lacks.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml
from render import EXAMPLES, rendered

pytestmark = pytest.mark.usefixtures("isolated_environment")

BOTH = EXAMPLES / "both-lite.yaml"
LOCAL = EXAMPLES / "local-lite.yaml"
GCP = EXAMPLES / "gcp-only.yaml"
ALL = {"both": BOTH, "local": LOCAL, "gcp": GCP}

WORKFLOWS = ".github/workflows"
PLAN_WORKFLOW = "gcp-plan.yml"
KIND_WORKFLOW = "gcp-on-kind.yml"
SETTINGS_SCRIPT = "scripts/github/apply-settings.sh"
RULESET = ".github/rulesets/main.json"

PLAN_OR_APPLY = re.compile(r"(^|[^\w-])(tofu|terraform)([^\w-].*[^\w-])?(plan|apply|destroy)([^\w-]|$)")
CLOUD_IDENTITY = re.compile(
    r"google-github-actions/auth|credentials_json|workload_identity_provider"
    r"|GOOGLE_APPLICATION_CREDENTIALS|GOOGLE_GHA_CREDS_PATH|CLOUDSDK_AUTH|gcloud\s+auth"
)
OIDC = re.compile(r"id-token:\s*write")
OTHER_SECRET = re.compile(r"secrets\.(?!GITHUB_TOKEN([^\w]|$))")
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
A_TOKEN = re.compile(
    r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_|GH_TOKEN|GITHUB_TOKEN|GH_ENTERPRISE_TOKEN|Authorization|auth\s+token",
    re.IGNORECASE,
)
SHOWN = 20


def _workflows(root: Path) -> dict[str, dict[str, Any]]:
    folder = root / WORKFLOWS
    return {
        path.name: yaml.safe_load(path.read_text(encoding="utf-8"))
        for path in sorted(folder.glob("*.yml"))
    }


def _jobs(root: Path) -> dict[str, tuple[str, dict[str, Any]]]:
    """Job id to (workflow file, job), over every workflow of the render."""
    found: dict[str, tuple[str, dict[str, Any]]] = {}
    for name, workflow in _workflows(root).items():
        for job_id, job in (workflow.get("jobs") or {}).items():
            found[job_id] = (name, job)
    return found


def _job_names(root: Path) -> set[str]:
    return {str(job.get("name", job_id)) for job_id, (_, job) in _jobs(root).items()}


def _code_lines(path: Path) -> list[tuple[int, str]]:
    """The lines of a file with the YAML comments removed: a comment may name a forbidden command."""
    lines = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        code = re.sub(r"^\s*#.*$", "", line)
        code = re.sub(r"\s#.*$", "", code)
        if code.strip():
            lines.append((number, code))
    return lines


# Which jobs, under which targets.


def test_e2e_lite_follows_the_local_target() -> None:
    assert "e2e-lite" in _jobs(rendered(BOTH))
    assert "e2e-lite" in _jobs(rendered(LOCAL))
    assert "e2e-lite" not in _jobs(rendered(GCP))


def test_gcp_on_kind_needs_both_targets() -> None:
    assert "gcp-on-kind" in _jobs(rendered(BOTH))
    assert "gcp-on-kind" not in _jobs(rendered(LOCAL))
    assert "gcp-on-kind" not in _jobs(rendered(GCP))
    assert not (rendered(LOCAL) / WORKFLOWS / KIND_WORKFLOW).exists()
    assert not (rendered(GCP) / WORKFLOWS / KIND_WORKFLOW).exists()


def test_gcp_on_kind_has_a_workflow_of_its_own_without_the_oidc_token() -> None:
    root = rendered(BOTH)
    file, _ = _jobs(root)["gcp-on-kind"]
    assert file == KIND_WORKFLOW
    assert file != PLAN_WORKFLOW
    assert not OIDC.search("\n".join(text for _, text in _code_lines(root / WORKFLOWS / file)))


def test_gcp_on_kind_runs_e16_on_the_commit_under_test() -> None:
    root = rendered(BOTH)
    text = (root / WORKFLOWS / KIND_WORKFLOW).read_text(encoding="utf-8")
    assert "bash gcp/tests/e16-configsync-kind.sh" in text
    assert "tests/tools/install.sh" in text and "kind kubectl" in text
    assert "E16_REVISION" in text and "github.event.pull_request.head.sha" in text
    assert "persist-credentials: false" in text
    workflow = yaml.safe_load(text)
    assert workflow["permissions"] == {"contents": "read"}


def test_gcp_on_kind_says_why_it_does_not_run_on_a_private_repository() -> None:
    root = rendered(BOTH)
    workflow = _workflows(root)[KIND_WORKFLOW]
    steps = workflow["jobs"]["gcp-on-kind"]["steps"]
    e16 = [step for step in steps if "e16-configsync-kind.sh" in str(step.get("run", ""))]
    assert len(e16) == 1
    # The probe is what E16 needs: a read of the repository without a credential,
    # which a private repository refuses. The condition is on its output.
    probes = [step for step in steps if "git ls-remote" in str(step.get("run", ""))]
    assert len(probes) == 1 and probes[0].get("id"), "no step probes the anonymous read of the repository"
    assert f"steps.{probes[0]['id']}.outputs" in str(e16[0].get("if", "")), "E16 must wait for the probe"
    assert "GIT_TERMINAL_PROMPT" in str(probes[0].get("env", {})), "the probe must not wait for a login"
    assert "private repository" in str(probes[0]["run"]), "the log must say that the job skips a private repository"
    first_use = [index for index, step in enumerate(steps) if str(step.get("uses", "")).startswith("actions/checkout")]
    assert first_use and steps.index(probes[0]) < first_use[0], "the probe runs before any checkout, with no credential"


# Principle X and the pins, on every workflow of the render.


@pytest.mark.parametrize("target", sorted(ALL))
def test_no_workflow_but_the_plan_one_plans_applies_or_destroys(target: str) -> None:
    root = rendered(ALL[target])
    found = [
        f"{name}:{number}: {text.strip()}"
        for name in _workflows(root)
        if name != PLAN_WORKFLOW
        for number, text in _code_lines(root / WORKFLOWS / name)
        if PLAN_OR_APPLY.search(text)
    ]
    assert found == [], "\n".join(found[:SHOWN])


@pytest.mark.parametrize("target", sorted(ALL))
def test_no_workflow_but_the_plan_one_holds_a_cloud_identity_or_the_oidc_token(target: str) -> None:
    root = rendered(ALL[target])
    found = [
        f"{name}:{number}: {text.strip()}"
        for name in _workflows(root)
        if name != PLAN_WORKFLOW
        for number, text in _code_lines(root / WORKFLOWS / name)
        if CLOUD_IDENTITY.search(text) or OIDC.search(text) or OTHER_SECRET.search(text)
    ]
    assert found == [], "\n".join(found[:SHOWN])


@pytest.mark.parametrize("target", sorted(ALL))
def test_every_action_is_pinned_by_a_full_commit_sha(target: str) -> None:
    root = rendered(ALL[target])
    loose = []
    for name in _workflows(root):
        for number, text in _code_lines(root / WORKFLOWS / name):
            match = re.match(r"^[\s-]*uses:\s*(\S+)", text)
            if match is None or match.group(1).startswith("./"):
                continue
            if not PINNED.match(match.group(1).strip("\"'")):
                loose.append(f"{name}:{number}: {match.group(1)}")
    assert loose == [], "\n".join(loose[:SHOWN])


# The script of settings, run by the user.


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_render_holds_the_settings_script_and_the_ruleset(target: str) -> None:
    root = rendered(ALL[target])
    assert (root / SETTINGS_SCRIPT).is_file()
    assert (root / SETTINGS_SCRIPT).stat().st_mode & 0o111, "the script is not executable"
    assert (root / RULESET).is_file()


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_settings_script_is_valid_bash(target: str) -> None:
    script = rendered(ALL[target]) / SETTINGS_SCRIPT
    done = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_settings_script_passes_shellcheck(target: str) -> None:
    binary = shutil.which("shellcheck")
    if binary is None:
        pytest.skip("shellcheck is not on PATH here; the hook of pre-commit that runs it covers files of the repository only (E13-9)")
    script = rendered(ALL[target]) / SETTINGS_SCRIPT
    done = subprocess.run([binary, "-s", "bash", str(script)], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_settings_script_holds_no_token_and_uses_the_session_of_the_user(target: str) -> None:
    root = rendered(ALL[target])
    code = "\n".join(text for _, text in _code_lines(root / SETTINGS_SCRIPT))
    assert A_TOKEN.search(code) is None, A_TOKEN.search(code)
    assert "gh api" in code
    assert RULESET in code


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_settings_script_does_not_stay_silent_when_the_ruleset_is_refused(target: str) -> None:
    text = (rendered(ALL[target]) / SETTINGS_SCRIPT).read_text(encoding="utf-8")
    assert "require_code_owner_review" in text, "the script must say which setting is missing when GitHub refuses the ruleset"


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_readme_says_when_to_run_the_script(target: str) -> None:
    readme = (rendered(ALL[target]) / "README.md").read_text(encoding="utf-8")
    assert SETTINGS_SCRIPT in readme
    assert "administrat" in readme


def test_the_blueprint_page_lists_gcp_on_kind_and_the_settings_script() -> None:
    page = (rendered(BOTH) / "docs" / "blueprint.md").read_text(encoding="utf-8")
    assert "gcp-on-kind.yml" in page
    assert SETTINGS_SCRIPT in page
    only_local = (rendered(LOCAL) / "docs" / "blueprint.md").read_text(encoding="utf-8")
    assert "gcp-on-kind.yml" not in only_local


# The ruleset.


def _ruleset(root: Path) -> dict[str, Any]:
    loaded = json.loads((root / RULESET).read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def _rule(ruleset: dict[str, Any], kind: str) -> dict[str, Any]:
    (rule,) = [rule for rule in ruleset["rules"] if rule["type"] == kind]
    return dict(rule.get("parameters", {}))


def _required(root: Path) -> list[str]:
    checks = _rule(_ruleset(root), "required_status_checks")["required_status_checks"]
    return [check["context"] for check in checks]


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_ruleset_asks_for_the_review_of_the_code_owners(target: str) -> None:
    parameters = _rule(_ruleset(rendered(ALL[target])), "pull_request")
    assert parameters["require_code_owner_review"] is True
    assert parameters["allowed_merge_methods"] == ["squash"]


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_ruleset_requires_only_jobs_that_the_render_carries(target: str) -> None:
    root = rendered(ALL[target])
    required = _required(root)
    assert required, "a ruleset without a required check"
    assert len(required) == len(set(required))
    missing = sorted(set(required) - _job_names(root))
    assert missing == [], f"required checks that no job of the render carries: {missing}"


def test_the_required_checks_follow_the_targets_and_the_profile() -> None:
    """The two renders with `local` here are of the lite profile, which requires no e2e-standard (spec 003, D23).

    test_lite_profile.py checks that a render of the standard profile still requires it.
    A render for GCP alone requires its own scan-images (spec 003, T039), and no
    job of the local cluster.
    """
    local_jobs = {"e2e-lite", "scan-images"}
    assert local_jobs <= set(_required(rendered(LOCAL)))
    assert local_jobs <= set(_required(rendered(BOTH)))
    assert "e2e-standard" not in set(_required(rendered(LOCAL))) | set(_required(rendered(BOTH)))
    gcp_required = set(_required(rendered(GCP)))
    assert "scan-images" in gcp_required, "the ruleset of a gcp-only project does not require scan-images (T039)"
    assert not {"e2e-lite", "e2e-standard"} & gcp_required


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_ruleset_does_not_require_a_job_that_may_skip_or_wait_on_a_person(target: str) -> None:
    required = set(_required(rendered(ALL[target])))
    assert not required & {"gcp-on-kind", "plan", "offline-standard"}


# SECU review of 2026-12-03 on the settings script and the ruleset (E13-3, E13-11).

GITHUB_ACTIONS_APP_ID = 15368
REFUSED_EXIT_CODE = 3

STUB_GH = """#!/usr/bin/env bash
case "$*" in
  "api repos/o/r/rulesets")
    if [ "${STUB_RULESETS:-refuse}" = "refuse" ]; then
      echo "HTTP 403: Upgrade to GitHub Pro" >&2
      exit 1
    fi
    echo "[]"
    ;;
  *) exit 0 ;;
esac
"""


def _run_settings(tmp_path: Path, script: Path, rulesets: str) -> subprocess.CompletedProcess[str]:
    """The script against a `gh` that answers 403 (`refuse`) or an empty list (`list`) for the rulesets."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "gh"
    stub.write_text(STUB_GH, encoding="utf-8")
    stub.chmod(0o755)
    jq = shutil.which("jq")
    if jq is None:
        pytest.skip("jq is not on PATH here: the script needs it")
    (bin_dir / "jq").symlink_to(jq)
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "STUB_RULESETS": rulesets, "HOME": str(tmp_path)}
    return subprocess.run(
        ["bash", str(script), "o/r"], capture_output=True, text=True, check=False, env=env, cwd=tmp_path
    )


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_settings_script_fails_when_github_refuses_the_rulesets(target: str, tmp_path: Path) -> None:
    """A user who chains the script in another script must not believe that the ruleset is in place."""
    script = rendered(ALL[target]) / SETTINGS_SCRIPT
    done = _run_settings(tmp_path, script, "refuse")
    assert done.returncode == REFUSED_EXIT_CODE, done.stdout + done.stderr
    assert "Ruleset NOT applied" in done.stderr


def test_the_settings_script_succeeds_when_the_ruleset_is_posted(tmp_path: Path) -> None:
    script = rendered(BOTH) / SETTINGS_SCRIPT
    done = _run_settings(tmp_path, script, "list")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Ruleset main created." in done.stdout


@pytest.mark.parametrize("target", sorted(ALL))
def test_every_required_check_comes_from_the_github_actions_app(target: str) -> None:
    """Without an integration_id, another app could post a status with the same name."""
    checks = _rule(_ruleset(rendered(ALL[target])), "required_status_checks")["required_status_checks"]
    wrong = [check["context"] for check in checks if check.get("integration_id") != GITHUB_ACTIONS_APP_ID]
    assert wrong == [], f"checks without integration_id {GITHUB_ACTIONS_APP_ID}: {wrong}"


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_readme_does_not_claim_what_github_does_not_document(target: str) -> None:
    """E13-11: the owner review at zero approvals, and the approvals that a workflow may give."""
    readme = (rendered(ALL[target]) / "README.md").read_text(encoding="utf-8")
    assert "zéro approbation" in readme
    assert "can_approve_pull_request_reviews" in readme


# A project for GCP alone scans the images that it builds (spec 003, T039; E22-14, RS-08).
#
# The job scan-images of the renders with `local` lives in e2e.yml and reads the
# inventory of the local layer, so a gcp-only project sent the API and the front
# to production with no scan and no SBOM. Its own scan-images builds both images
# on the runner and pushes nothing, runs Trivy with the threshold of
# security/scan-policy.yaml and the exceptions of security/scan-exceptions.yaml,
# scans the lock file of the front, keeps the CycloneDX SBOM of each image 90
# days, and the ruleset of the project requires it (the test of the required
# checks above). The script runs here against the fakes of the render
# (tests/static/fakes/), the ones that S26 reads it through.

SCAN_JOB = "scan-images"
SCAN_SCRIPT = "tests/scan/scan-built-images.sh"
SCAN_EXCEPTIONS = "security/scan-exceptions.yaml"
FAKES = "tests/static/fakes"
SBOM_DAYS = 90
GCP_HOST = "demo-gcp.invalid"
BUILT = {"api": "src/Api/Dockerfile", "front": "src/front/Dockerfile"}
FIRST_PARTY_ACTIONS = ("actions/checkout@", "actions/upload-artifact@")
PUSH = re.compile(r"docker\s+(push|login)|--push\b|docker/(login-action|build-push-action)|packages:\s*write")
PASS_LINE = "no blocking image carries a vulnerability at or above the threshold without a valid exception"
TOOLS_REQUIRED = "CELIAN_MATRIX_TOOLS"
SCAN_TIMEOUT_SECONDS = 120
EXCEPTION_DAYS = 30


def _gcp_scan_job() -> tuple[Path, str, dict[str, Any]]:
    root = rendered(GCP)
    jobs = _jobs(root)
    assert SCAN_JOB in jobs, (
        "no job scan-images in the workflows of the gcp-only render: the API and the front go to production unscanned (E22-14)"
    )
    file, job = jobs[SCAN_JOB]
    return root, file, job


def _triggers(workflow: dict[Any, Any]) -> Any:
    """`on:` of a workflow: YAML 1.1, which PyYAML reads, makes the key `on` the boolean true."""
    return workflow.get("on", workflow.get(True))


def _steps(job: dict[str, Any]) -> list[dict[str, Any]]:
    return [step for step in job.get("steps", []) if isinstance(step, dict)]


def test_a_gcp_only_project_has_a_scan_images_job_on_every_pull_request() -> None:
    root, file, job = _gcp_scan_job()
    workflow = _workflows(root)[file]
    triggers = _triggers(workflow)
    assert "pull_request" in triggers
    assert triggers["push"]["branches"] == ["main"]
    assert workflow["permissions"] == {"contents": "read"}
    assert job.get("name") == SCAN_JOB
    assert {"permissions", "if", "continue-on-error"}.isdisjoint(job), "the job keeps the read token and runs on every pull request"
    assert isinstance(job.get("timeout-minutes"), int)
    for step in _steps(job):
        assert {"if", "continue-on-error"}.isdisjoint(step), step


def test_the_scan_job_of_a_gcp_only_project_installs_its_tools_from_the_project() -> None:
    _root, _file, job = _gcp_scan_job()
    steps = _steps(job)
    uses = [str(step["uses"]) for step in steps if "uses" in step]
    assert uses and all(name.startswith(FIRST_PARTY_ACTIONS) for name in uses), f"third-party action in the scan job: {uses}"
    checkouts = [step for step in steps if str(step.get("uses", "")).startswith("actions/checkout@")]
    assert len(checkouts) == 1 and checkouts[0].get("with", {}).get("persist-credentials") is False
    installs = [step for step in steps if "tests/tools/install.sh" in str(step.get("run", ""))]
    assert len(installs) == 1, "Trivy and conftest come from tests/tools/install.sh, checked against SHA256SUMS (S17)"
    assert {"trivy", "conftest"} <= set(str(installs[0]["run"]).split()), installs[0]["run"]


def test_the_scan_job_of_a_gcp_only_project_keeps_the_sbom_90_days() -> None:
    root, _file, job = _gcp_scan_job()
    steps = _steps(job)
    scans = [step for step in steps if f"bash {SCAN_SCRIPT}" in str(step.get("run", ""))]
    assert len(scans) == 1, f"the job does not run {SCAN_SCRIPT}"
    assert (root / SCAN_SCRIPT).is_file()
    sbom_dir = re.search(r'--sbom-dir\s+"\$RUNNER_TEMP/([\w-]+)"', str(scans[0]["run"]))
    assert sbom_dir, scans[0]["run"]
    uploads = [step for step in steps if str(step.get("uses", "")).startswith("actions/upload-artifact@")]
    assert len(uploads) == 1
    kept = uploads[0]["with"]
    assert kept["path"] == "${{ runner.temp }}/" + sbom_dir.group(1)
    assert kept["retention-days"] == SBOM_DAYS
    assert kept["if-no-files-found"] == "error"
    assert steps.index(scans[0]) < steps.index(uploads[0])


def test_nothing_in_the_scan_of_a_gcp_only_project_pushes_an_image() -> None:
    root, file, _job = _gcp_scan_job()
    found = [
        f"{name}:{number}: {text.strip()}"
        for name, path in ((file, root / WORKFLOWS / file), (SCAN_SCRIPT, root / SCAN_SCRIPT))
        for number, text in _code_lines(path)
        if PUSH.search(text)
    ]
    assert found == [], "\n".join(found)


def test_the_blueprint_page_of_a_gcp_only_project_describes_its_scan() -> None:
    root, file, _job = _gcp_scan_job()
    page = (root / "docs" / "blueprint.md").read_text(encoding="utf-8")
    assert f"`{SCAN_JOB}`" in page
    assert file in page
    assert "Aucun job de ce projet ne scanne" not in page


def _scan_sandbox(tmp_path: Path) -> tuple[Path, Path, dict[str, str]]:
    """A copy of the gcp-only render, and a PATH where the fakes of the render stand for trivy and docker."""
    conftest = shutil.which("conftest")
    if conftest is None:
        if os.environ.get(TOOLS_REQUIRED) == "1":
            pytest.fail(f"{TOOLS_REQUIRED}=1 and conftest is not on PATH")
        pytest.skip("conftest is not on PATH: the decision of the scan needs it")
    project = tmp_path / "project"
    shutil.copytree(rendered(GCP), project, symlinks=True)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("trivy", "docker"):
        fake = project / FAKES / name
        assert fake.is_file(), f"{FAKES}/{name} is not in the gcp-only render: S26 reads the scan through it"
        shutil.copy2(fake, bin_dir / name)
        (bin_dir / name).chmod(0o755)
    (bin_dir / "conftest").symlink_to(conftest)
    modes = {"mode": "ok", "built-mode": "clean", "fs-mode": "clean", "docker-mode": "ok", "built-platform": "amd64"}
    for name, value in modes.items():
        (bin_dir / name).write_text(f"{value}\n", encoding="utf-8")
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "HOME": str(tmp_path), "TMPDIR": str(tmp_path)}
    return project, bin_dir, env


def _run_scan(project: Path, env: dict[str, str], sbom: Path) -> tuple[int, str]:
    done = subprocess.run(
        ["bash", SCAN_SCRIPT, "--sbom-dir", str(sbom)],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        timeout=SCAN_TIMEOUT_SECONDS,
        check=False,
    )
    return done.returncode, done.stdout + done.stderr


def test_the_scan_of_a_gcp_only_project_builds_both_images_and_keeps_their_sbom(tmp_path: Path) -> None:
    project, bin_dir, env = _scan_sandbox(tmp_path)
    sbom = tmp_path / "sbom"
    status, output = _run_scan(project, env, sbom)
    assert status == 0, output
    assert PASS_LINE in output
    docker = (bin_dir / "docker.log").read_text(encoding="utf-8").splitlines()
    builds = [line for line in docker if line.startswith("ARGS build|")]
    assert len(builds) == len(BUILT), docker
    for name, dockerfile in BUILT.items():
        assert any(
            f"|--tag|{GCP_HOST}/{name}:scan|" in line
            and "|--target|runtime|" in line
            and "|--platform|linux/amd64|" in line
            and f"/{dockerfile}|" in line
            for line in builds
        ), builds
        assert f"ARGS rmi|{GCP_HOST}/{name}:scan" in docker
    assert {line.split("|")[0] for line in docker} <= {"ARGS context", "ARGS build", "ARGS rmi"}, docker
    for name in ("api-amd64", "front-amd64", "front-lock-amd64"):
        kept = sbom / f"{name}.cdx.json"
        assert kept.is_file() and kept.stat().st_size > 0, f"no SBOM {kept.name}"
    trivy = [line for line in (bin_dir / "trivy.log").read_text(encoding="utf-8").splitlines() if line.startswith("ARGS ")]
    assert any(line.startswith("ARGS fs|") and "|--scanners|vuln|" in line for line in trivy), "the lock file of the front is not scanned"


def test_the_scan_of_a_gcp_only_project_blocks_a_finding_at_the_threshold(tmp_path: Path) -> None:
    project, bin_dir, env = _scan_sandbox(tmp_path)
    (bin_dir / "built-mode").write_text("high\n", encoding="utf-8")
    status, output = _run_scan(project, env, tmp_path / "sbom")
    assert status != 0, output
    assert f"{GCP_HOST}/api: CVE-2099-1001 (HIGH)" in output
    assert "class blocking" in output


def test_the_scan_of_a_gcp_only_project_reads_the_exceptions_of_the_project(tmp_path: Path) -> None:
    project, bin_dir, env = _scan_sandbox(tmp_path)
    (bin_dir / "built-mode").write_text("high\n", encoding="utf-8")
    today = datetime.datetime.now(datetime.timezone.utc).date()
    entries = [
        {
            "vulnerability": "CVE-2099-1001",
            "image": f"{GCP_HOST}/{name}",
            "justification": "fixture of the test: the finding of the fake cannot reach a user",
            "written": today.isoformat(),
            "expires": (today + datetime.timedelta(days=EXCEPTION_DAYS)).isoformat(),
        }
        for name in BUILT
    ]
    (project / SCAN_EXCEPTIONS).write_text(yaml.safe_dump({"exceptions": entries}), encoding="utf-8")
    status, output = _run_scan(project, env, tmp_path / "sbom")
    assert status == 0, output
    assert "covered by an exception" in output


# E16b-5: two controls of a gcp-only render no longer name what the render lacks.


def test_s18_of_a_gcp_only_project_takes_the_root_alone(tmp_path: Path) -> None:
    """The catalog served the sums of kind, which a render without `local` does not check."""
    root = rendered(GCP)
    done = subprocess.run(
        ["bash", str(root / "tests/static/s18-readme.sh"), str(root), str(tmp_path / "catalog.yaml")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 2, done.stdout + done.stderr
    assert "usage: s18-readme.sh [root]" in done.stderr


def test_s26_of_a_gcp_only_project_names_only_scan_files_of_the_render() -> None:
    root = rendered(GCP)
    text = (root / "tests/static/s26-scan-policy.sh").read_text(encoding="utf-8")
    named = re.findall(r'^[a-z0-9_]+="(tests/scan/[^"]+)"', text, re.MULTILINE)
    assert named, "S26 of a gcp-only render reads no scan script"
    missing = [path for path in named if not (root / path).is_file()]
    assert missing == [], f"S26 names files of tests/scan/ that the render lacks: {missing}"
