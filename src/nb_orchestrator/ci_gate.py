"""Read-only, fail-closed GitHub Actions evidence gate for UPAOI changes.

The result is a CI-evidence check, NOT a merge authorization or a production
approval. GitHub's protected-branch rules and independent review remain decisive.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPOSITORY = "NeuralBlitz/UPAOI"
WORKFLOW = "Test UPAOI"
REQUIRED_JOBS = frozenset({"unit-tests (3.10)", "unit-tests (3.12)", "unit-tests (3.13)"})
_SHA = re.compile(r"[0-9a-f]{40}\Z")
# Accept *only* the precisely constructed endpoint/query shapes. Broad query
# allowance would let a future caller smuggle unrelated API paths or parameters.
_ALLOWED_PATHS = (
    re.compile(r"/repos/NeuralBlitz/UPAOI/pulls/[1-9][0-9]{0,6}\Z"),
    re.compile(r"/repos/NeuralBlitz/UPAOI/git/ref/heads/main\Z"),
    re.compile(r"/repos/NeuralBlitz/UPAOI/actions/runs\?head_sha=[0-9a-f]{40}&event=(?:push|pull_request)&per_page=100\Z"),
    re.compile(r"/repos/NeuralBlitz/UPAOI/actions/runs/[1-9][0-9]{0,15}/jobs\?per_page=100\Z"),
)


class CiEvidenceUnavailable(Exception):
    """CI evidence cannot be authenticated or evaluated safely."""


@dataclass(frozen=True)
class GateVerdict:
    state: str
    reason: str
    pr: int
    head_sha: str
    main_sha: str

    def as_json(self) -> dict[str, str | int | bool]:
        return {"schema": "upaoi.ci-merge-evidence.v1", "state": self.state,
                "reason": self.reason, "pull_request": self.pr,
                "head_sha": self.head_sha, "main_sha": self.main_sha,
                "merge_approved": False, "release_approved": False}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def github_json(path: str) -> dict[str, Any]:
    """Bounded GET to a fixed official host. Never expose tokens or error bodies."""
    if not isinstance(path, str) or not any(rule.fullmatch(path) for rule in _ALLOWED_PATHS):
        raise CiEvidenceUnavailable("invalid CI evidence resource")
    token = os.environ.get("UPAOI_GITHUB_TOKEN", "")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "UPAOI-CI-Evidence/1",
               "X-GitHub-Api-Version": "2022-11-28", "Cache-Control": "no-cache"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request("https://api.github.com" + path, headers=headers, method="GET")
    try:
        with build_opener(_NoRedirect()).open(request, timeout=10) as response:
            if getattr(response, "status", None) != 200:
                raise CiEvidenceUnavailable("GitHub CI evidence unavailable")
            body = response.read(1_048_577)
    except (HTTPError, URLError, TimeoutError, OSError):
        raise CiEvidenceUnavailable("GitHub CI evidence unavailable") from None
    if len(body) > 1_048_576:
        raise CiEvidenceUnavailable("GitHub CI evidence exceeds safety limit")
    try:
        def unique_members(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate evidence member")
                result[key] = value
            return result
        def reject_constant(value):
            raise ValueError("invalid evidence constant")
        data = json.loads(body.decode("utf-8"), object_pairs_hook=unique_members,
                          parse_constant=reject_constant)
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise CiEvidenceUnavailable("GitHub CI evidence is not JSON") from None
    if not isinstance(data, dict):
        raise CiEvidenceUnavailable("GitHub CI evidence is malformed")
    return data


def _one_run(runs: dict[str, Any], *, sha: str, event: str) -> dict[str, Any] | None:
    if not isinstance(runs, dict):
        raise CiEvidenceUnavailable("workflow run evidence is malformed")
    items = runs.get("workflow_runs")
    if (not isinstance(items, list) or type(runs.get("total_count")) is not int
            or runs["total_count"] != len(items)
            or any(not isinstance(row, dict) for row in items)):
        raise CiEvidenceUnavailable("workflow run list is incomplete or malformed")
    candidates = [v for v in items if isinstance(v, dict)
                  and v.get("head_sha") == sha and v.get("name") == WORKFLOW
                  and v.get("event") == event]
    if not candidates:
        return None
    # A queued/failed newer attempt cannot be obscured by an older success.
    if any(type(v.get("id")) is not int or not 1 <= v["id"] < 10**16 for v in candidates):
        raise CiEvidenceUnavailable("workflow run id is malformed")
    if len({v["id"] for v in candidates}) != len(candidates):
        raise CiEvidenceUnavailable("duplicate workflow run id")
    return max(candidates, key=lambda v: v["id"])


def _passed(run: dict[str, Any] | None, get: Callable[[str], dict[str, Any]]) -> bool:
    if run is None or run.get("status") != "completed" or run.get("conclusion") != "success":
        return False
    jobs = get(f"/repos/NeuralBlitz/UPAOI/actions/runs/{run['id']}/jobs?per_page=100")
    if not isinstance(jobs, dict):
        raise CiEvidenceUnavailable("CI job evidence malformed")
    rows = jobs.get("jobs")
    if (not isinstance(rows, list) or type(jobs.get("total_count")) is not int
            or jobs["total_count"] != len(rows)):
        raise CiEvidenceUnavailable("CI job evidence incomplete")
    names = [row.get("name") for row in rows if isinstance(row, dict)]
    if (len(rows) != len(REQUIRED_JOBS) or len(names) != len(rows)
            or any(not isinstance(name, str) for name in names)
            or set(names) != REQUIRED_JOBS):
        return False
    return all(row.get("status") == "completed" and row.get("conclusion") == "success"
               for row in rows)


def verify_ci_evidence(pr_number: int, expected_head: str, expected_main: str,
                       get: Callable[[str], dict[str, Any]] | None = None) -> GateVerdict:
    """Require current PR + current main to have exact-SHA green hosted CI.

    The result does not perform any merge, infer repository protections or
    attest to independent security review. Failure to fetch is a HOLD, not success.
    """
    if type(pr_number) is not int or not 1 <= pr_number <= 1_000_000:
        raise ValueError("invalid pull request number")
    if not isinstance(expected_head, str) or not _SHA.fullmatch(expected_head):
        raise ValueError("invalid expected pull request SHA")
    if not isinstance(expected_main, str) or not _SHA.fullmatch(expected_main):
        raise ValueError("invalid expected main SHA")

    def verdict(reason: str, *, ready: bool = False) -> GateVerdict:
        return GateVerdict("CI_EVIDENCE_VERIFIED" if ready else "HOLD", reason,
                           pr_number, expected_head, expected_main)

    if get is None:
        get = github_json

    def check_refs() -> str | None:
        pr = get(f"/repos/NeuralBlitz/UPAOI/pulls/{pr_number}")
        main_ref = get("/repos/NeuralBlitz/UPAOI/git/ref/heads/main")
        if (not isinstance(pr, dict) or pr.get("number") != pr_number
                or not isinstance(main_ref, dict)
                or not isinstance(main_ref.get("object"), dict)
                or main_ref["object"].get("sha") != expected_main):
            return "main SHA changed or unavailable"
        head = pr.get("head")
        base = pr.get("base")
        if not isinstance(head, dict) or not isinstance(base, dict):
            return "pull request identity unavailable"
        if (pr.get("state") != "open" or pr.get("draft") is not False
                or pr.get("mergeable") is not True or head.get("sha") != expected_head
                or base.get("ref") != "main" or base.get("sha") != expected_main
                or not isinstance(head.get("repo"), dict)
                or not isinstance(base.get("repo"), dict)
                or head["repo"].get("full_name") != REPOSITORY
                or base["repo"].get("full_name") != REPOSITORY):
            return "pull request not currently merge-ready or refs changed"

        return None

    reason = check_refs()
    if reason is not None:
        return verdict(reason)

    for sha, event in ((expected_main, "push"), (expected_head, "pull_request")):
        runs = get(f"/repos/NeuralBlitz/UPAOI/actions/runs?head_sha={sha}&event={event}&per_page=100")
        run = _one_run(runs, sha=sha, event=event)
        if not _passed(run, get):
            return verdict(f"required {event} CI evidence missing, queued, or unsuccessful")
    # Narrow (but cannot eliminate) the check/merge race by reading refs again.
    reason = check_refs()
    if reason is not None:
        return verdict(reason)
    return verdict("exact-SHA hosted CI matrix passed; independent review still required", ready=True)


def check_ci_premerge(pr_number: int, head_sha: str, main_sha: str) -> dict[str, str | int | bool]:
    try:
        return verify_ci_evidence(pr_number, head_sha, main_sha).as_json()
    except CiEvidenceUnavailable:
        return GateVerdict("HOLD", "GitHub CI evidence unavailable", pr_number,
                           head_sha, main_sha).as_json()
