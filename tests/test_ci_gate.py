"""Network-free CI evidence gate contract and adversarial cases."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import unittest
from unittest.mock import patch, MagicMock

from nb_orchestrator.ci_gate import (CiEvidenceUnavailable, REPOSITORY,
                                      check_ci_premerge, github_json, verify_ci_evidence)

MAIN = "64372475402f263ef5b2a7539ce926e18d3941a0"
HEAD = "4911462c4daef140a5b88ebfe6d7dd5a5ee872e5"
JOBS = ["unit-tests (3.10)", "unit-tests (3.12)", "unit-tests (3.13)"]
ROOT = "/repos/NeuralBlitz/UPAOI"


class Fixture:
    def __init__(self):
        self.calls = []
        self.data = {
            f"{ROOT}/pulls/22": {
                "number": 22, "state": "open", "draft": False, "mergeable": True,
                "head": {"sha": HEAD, "repo": {"full_name": REPOSITORY}},
                "base": {"ref": "main", "sha": MAIN, "repo": {"full_name": REPOSITORY}}},
            f"{ROOT}/git/ref/heads/main": {"object": {"sha": MAIN}},
        }
        for sha, event, run_id in ((MAIN, "push", 991), (HEAD, "pull_request", 992)):
            self.data[f"{ROOT}/actions/runs?head_sha={sha}&event={event}&per_page=100"] = {
                "total_count": 1,
                "workflow_runs": [{"id": run_id, "name": "Test UPAOI", "event": event,
                                   "head_sha": sha, "status": "completed", "conclusion": "success"}]}
            self.data[f"{ROOT}/actions/runs/{run_id}/jobs?per_page=100"] = {
                "total_count": 3,
                "jobs": [{"name": name, "status": "completed", "conclusion": "success"}
                         for name in JOBS]}

    def fetch(self, path):
        self.calls.append(path)
        return copy.deepcopy(self.data[path])


class CiGateContractTests(unittest.TestCase):
    def setUp(self):
        self.fixture = Fixture()

    def check(self):
        return verify_ci_evidence(22, HEAD, MAIN, self.fixture.fetch)

    def test_full_matrix_yields_ci_evidence_verified_but_no_merge_approval(self):
        v = self.check().as_json()
        self.assertEqual(v["state"], "CI_EVIDENCE_VERIFIED")
        self.assertFalse(v["merge_approved"])
        self.assertFalse(v["release_approved"])
        self.assertEqual(len(self.fixture.calls), 8)

    def test_main_sha_moved_fails_before_fetching_ci(self):
        self.fixture.data[f"{ROOT}/git/ref/heads/main"]["object"]["sha"] = HEAD
        self.assertEqual(self.check().reason, "main SHA changed or unavailable")
        self.assertEqual(len(self.fixture.calls), 2)

    def test_pr_head_changed_or_wrong_base(self):
        pr = self.fixture.data[f"{ROOT}/pulls/22"]
        pr["head"]["sha"] = MAIN
        self.assertEqual(self.check().state, "HOLD")
        pr["head"]["sha"] = HEAD
        pr["base"]["ref"] = "a-feature-branch"
        self.assertEqual(self.check().state, "HOLD")

    def test_draft_closed_or_unmergeable(self):
        pr = self.fixture.data[f"{ROOT}/pulls/22"]
        for key, value in (("draft", True), ("state", "closed"), ("mergeable", None)):
            with self.subTest(field=key):
                old = pr[key]
                pr[key] = value
                self.assertEqual(self.check().state, "HOLD")
                pr[key] = old

    def test_fork_substitution_rejected(self):
        self.fixture.data[f"{ROOT}/pulls/22"]["head"]["repo"]["full_name"] = "Other/UPAOI"
        self.assertEqual(self.check().state, "HOLD")

    def test_queued_pr_run_blocks_even_if_main_green(self):
        pr_runs = self.fixture.data[f"{ROOT}/actions/runs?head_sha={HEAD}&event=pull_request&per_page=100"]
        pr_runs["workflow_runs"][0].update(status="queued", conclusion=None)
        self.assertEqual(self.check().state, "HOLD")
        self.assertIn("pull_request", self.check().reason)

    def test_queued_main_run_blocks_even_if_pr_green(self):
        main_runs = self.fixture.data[f"{ROOT}/actions/runs?head_sha={MAIN}&event=push&per_page=100"]
        main_runs["workflow_runs"][0].update(status="queued", conclusion=None)
        self.assertEqual(self.check().state, "HOLD")
        self.assertIn("push", self.check().reason)

    def test_newer_queued_run_cannot_be_hidden_by_older_success(self):
        key=f"{ROOT}/actions/runs?head_sha={HEAD}&event=pull_request&per_page=100"
        runs=self.fixture.data[key]
        newer={**runs["workflow_runs"][0], "id": 1001, "status": "queued", "conclusion": None}
        runs["workflow_runs"].insert(0, newer)
        runs["total_count"] = 2
        self.assertEqual(self.check().state, "HOLD")

    def test_matrix_job_failure_or_duplicate_blocks(self):
        key=f"{ROOT}/actions/runs/992/jobs?per_page=100"
        jobs=self.fixture.data[key]
        jobs["jobs"][0]["conclusion"] = "failure"
        self.assertEqual(self.check().state, "HOLD")
        jobs["jobs"][0]["conclusion"] = "success"
        jobs["jobs"][1]["name"] = JOBS[0]
        self.assertEqual(self.check().state, "HOLD")

    def test_incomplete_paginated_job_evidence_denied(self):
        key=f"{ROOT}/actions/runs/992/jobs?per_page=100"
        self.fixture.data[key]["total_count"] = 101
        with self.assertRaises(CiEvidenceUnavailable):
            self.check()

    def test_missing_workflow_run_does_not_count_as_success(self):
        key=f"{ROOT}/actions/runs?head_sha={HEAD}&event=pull_request&per_page=100"
        self.fixture.data[key]["workflow_runs"] = []
        self.fixture.data[key]["total_count"] = 0
        self.assertEqual(self.check().state, "HOLD")

    def test_inconsistent_run_counts_and_duplicate_ids_fail_closed(self):
        key = f"{ROOT}/actions/runs?head_sha={HEAD}&event=pull_request&per_page=100"
        original = copy.deepcopy(self.fixture.data[key])
        for count in (-1, 0, 2, True):
            with self.subTest(count=count), self.assertRaises(CiEvidenceUnavailable):
                self.fixture.data[key] = {**original, "total_count": count}
                self.check()
        self.fixture.data[key] = {"total_count": 2,
                                  "workflow_runs": original["workflow_runs"] * 2}
        with self.assertRaises(CiEvidenceUnavailable):
            self.check()

    def test_malformed_job_names_hold_without_type_error(self):
        key = f"{ROOT}/actions/runs/992/jobs?per_page=100"
        self.fixture.data[key]["jobs"][0]["name"] = ["not a name"]
        self.assertEqual(self.check().state, "HOLD")

    def test_ref_change_during_ci_fetch_holds(self):
        key = f"{ROOT}/git/ref/heads/main"
        def moving_fetch(path):
            result = self.fixture.fetch(path)
            if path == key:
                self.fixture.data[key]["object"]["sha"] = HEAD
            return result
        self.assertEqual(verify_ci_evidence(22, HEAD, MAIN, moving_fetch).state, "HOLD")

    def test_wrong_pr_number_holds(self):
        self.fixture.data[f"{ROOT}/pulls/22"]["number"] = 23
        self.assertEqual(self.check().state, "HOLD")

    def test_malformed_inputs_and_invalid_api_paths_denied(self):
        with self.assertRaises(ValueError):
            verify_ci_evidence(True, HEAD, MAIN, self.fixture.fetch)
        with self.assertRaises(ValueError):
            verify_ci_evidence(22, "wrong", MAIN, self.fixture.fetch)
        with self.assertRaises(CiEvidenceUnavailable):
            github_json("/repos/Other/UPAOI/pulls/22")
        with self.assertRaises(CiEvidenceUnavailable):
            github_json("/repos/NeuralBlitz/UPAOI/../Other/repo")

    def test_public_ci_failure_has_no_credentials_or_exception_details(self):
        with patch("nb_orchestrator.ci_gate.github_json", side_effect=CiEvidenceUnavailable("TOKEN_SECRET")):
            verdict = check_ci_premerge(22, HEAD, MAIN)
        self.assertEqual(verdict["state"], "HOLD")
        self.assertNotIn("TOKEN_SECRET", json.dumps(verdict))

    def test_actual_get_adapter_permits_only_canonical_query_endpoints(self):
        response = MagicMock()
        response.status = 200
        response.read.return_value = b'{"ok": true}'
        response.__enter__.return_value = response
        opener = MagicMock()
        opener.open.return_value = response
        with patch("nb_orchestrator.ci_gate.build_opener", return_value=opener):
            for path in (
                f"{ROOT}/pulls/22",
                f"{ROOT}/git/ref/heads/main",
                f"{ROOT}/actions/runs?head_sha={HEAD}&event=pull_request&per_page=100",
                f"{ROOT}/actions/runs?head_sha={MAIN}&event=push&per_page=100",
                f"{ROOT}/actions/runs/992/jobs?per_page=100",
            ):
                with self.subTest(path=path):
                    self.assertEqual(github_json(path), {"ok": True})
                    self.assertEqual(opener.open.call_args.args[0].full_url,
                                     "https://api.github.com" + path)

    def test_actual_get_adapter_rejects_query_injection_and_unexpected_paths(self):
        for path in (
            f"{ROOT}/actions/runs?head_sha={HEAD}&event=push&per_page=100&other=true",
            f"{ROOT}/actions/runs?head_sha={HEAD}&event=delete&per_page=100",
            f"{ROOT}/actions/runs/992/jobs?per_page=100&extra=1",
            f"{ROOT}/pulls/22/../other",
        ):
            with self.subTest(path=path), self.assertRaises(CiEvidenceUnavailable):
                github_json(path)

    def test_cli_offline_invalid_configuration_never_fetches(self):
        result = subprocess.run([sys.executable, "-m", "nb_orchestrator.cli", "ci-premerge",
                                 "--pr-number", "22", "--expected-head", "invalid",
                                 "--expected-main", MAIN], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
