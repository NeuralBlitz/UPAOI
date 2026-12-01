"""M3.7 verifier-owned reviewer challenge acceptance: offline synthetic records only."""
from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from nb_orchestrator.pilot_reconciliation import (
    OBSERVATION_SCHEMA, OBSERVATION_STATUS, REVIEW_SCHEMA, SIGNED_SCHEMA,
    ReviewRejected, reviewer_signing_bytes,
)
from nb_orchestrator.pilot_review_ledger import ReviewChallengeLedger, ISSUE_TTL_SECONDS

REPO = "NeuralBlitz/UPAOI"
PAGE = "41325ca4-47c1-81ac-82ae-e167d8fe80fd"
KID = "separate-staging-reviewer"
EXPECTED = (("github", "repository.get", "ABCD:1234:ABCD:0001"),
            ("notion", "page.get", "aaaaaaaa-1111-2222-3333-444444444444"),
            ("notion", "blocks.children.get", "bbbbbbbb-1111-2222-3333-444444444444"))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True).encode()).hexdigest()


class ReviewerLedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = str(Path(self.tmp.name) / "review-ledger.sqlite")
        self.now = int(time.time())
        self.signer = Ed25519PrivateKey.generate()
        public = self.signer.public_key().public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw)
        self.env = {"UPAOI_ALLOWED_REPO": REPO,
                    "UPAOI_ALLOWED_NOTION_PAGE": PAGE,
                    "UPAOI_M3_REVIEWER_KID": KID,
                    "UPAOI_M3_REVIEWER_ED25519_PUBLIC_KEY_B64": base64.b64encode(public).decode()}
        self.rows = [{"provider": p, "operation": o, "provider_request_id": rid}
                     for p, o, rid in EXPECTED]
        self.obs = {"schema": OBSERVATION_SCHEMA, "status": OBSERVATION_STATUS,
                    "identity_claims_verified": True,
                    "configured_sources_digest": digest({"repo": REPO, "page": PAGE}),
                    "captured_at_unix": self.now - 75,
                    "provider_requests": self.rows,
                    "provider_requests_digest": digest(self.rows),
                    "network_log_independently_reconciled": False,
                    "release_approved": False}

    def issue(self, *, now=None):
        with ReviewChallengeLedger(self.path, create=True) as ledger:
            return ledger.issue(self.obs, self.env, now=self.now if now is None else now)

    def signed(self, issued):
        payload = {"schema": REVIEW_SCHEMA, "reviewer_key_id": KID,
                   "review_challenge": issued["challenge"],
                   "issued_at_unix": self.now + 1, "expires_at_unix": self.now + 600,
                   "observation_sha256": digest(self.obs),
                   "configured_sources_digest": digest({"repo": REPO, "page": PAGE}),
                   "provider_records": [
                       {"provider": p, "operation": o, "provider_request_id": rid,
                        "observed_at_unix": self.now - 70, "http_method": "GET",
                        "http_status": 200, "log_source": "provider_admin_export",
                        "log_record_sha256": "c" * 64}
                       for p, o, rid in EXPECTED],
                   "reviewer_assertion": "RECORD_MATCH_ASSERTED_NOT_PROVEN"}
        signature = self.signer.sign(reviewer_signing_bytes(payload))
        return {"schema": SIGNED_SCHEMA, "payload": payload,
                "signature_b64url": base64.urlsafe_b64encode(signature).decode().rstrip("=")}

    def accept(self, signed, *, now=None, env=None):
        with ReviewChallengeLedger(self.path) as ledger:
            return ledger.accept(self.obs, signed, self.env if env is None else env,
                                 now=self.now + 2 if now is None else now)

    def test_issue_and_accept_is_single_use_and_not_release_authority(self):
        issued = self.issue()
        result = self.accept(self.signed(issued))
        self.assertTrue(result["reviewer_signature_verified"])
        self.assertTrue(result["single_use"])
        self.assertTrue(result["challenge_consumed"])
        self.assertFalse(result["release_approved"])
        self.assertFalse(result["provider_log_authenticity_independently_established"])
        self.assertFalse(result["provider_logs_directly_accessed"])
        self.assertEqual(result["status"], "REVIEWER_ASSERTION_VERIFIED_ONCE_PENDING_EXTERNAL_AUDIT")
        serialized = json.dumps(result)
        for sensitive in (REPO, PAGE, KID, "ABCD:1234", issued["challenge"]):
            self.assertNotIn(sensitive, serialized)
        with self.assertRaises(ReviewRejected):
            self.accept(self.signed(issued))

    def test_invalid_signature_never_consumes_challenge(self):
        issued = self.issue()
        signed = self.signed(issued)
        signed["signature_b64url"] = "A" * 86
        with self.assertRaises(ReviewRejected):
            self.accept(signed)
        self.assertTrue(self.accept(self.signed(issued))["single_use"])

    def test_wrong_observation_never_consumes_challenge(self):
        issued = self.issue()
        self.obs["captured_at_unix"] -= 1
        with self.assertRaises(ReviewRejected):
            self.accept(self.signed(issued))
        self.obs["captured_at_unix"] += 1
        self.assertTrue(self.accept(self.signed(issued))["single_use"])

    def test_wrong_operator_source_rejected_without_consumption(self):
        issued = self.issue()
        wrong = dict(self.env, UPAOI_ALLOWED_REPO="Someone/Other")
        with self.assertRaises(ReviewRejected):
            self.accept(self.signed(issued), env=wrong)
        self.assertTrue(self.accept(self.signed(issued))["single_use"])

    def test_reviewer_pubkey_rebinding_rejected(self):
        issued = self.issue()
        other_key = Ed25519PrivateKey.generate().public_key().public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw)
        other = dict(self.env, UPAOI_M3_REVIEWER_ED25519_PUBLIC_KEY_B64=base64.b64encode(other_key).decode())
        with self.assertRaises(ReviewRejected):
            self.accept(self.signed(issued), env=other)
        self.assertTrue(self.accept(self.signed(issued))["single_use"])

    def test_reviewer_kid_rebinding_rejected(self):
        issued = self.issue()
        wrong = dict(self.env, UPAOI_M3_REVIEWER_KID="different-reviewer")
        with self.assertRaises(ReviewRejected):
            self.accept(self.signed(issued), env=wrong)
        self.assertTrue(self.accept(self.signed(issued))["single_use"])

    def test_independently_configured_challenge_cannot_be_overridden(self):
        issued = self.issue()
        wrong = dict(self.env, UPAOI_M3_REVIEW_CHALLENGE="a" * 64)
        with self.assertRaises(ReviewRejected):
            self.accept(self.signed(issued), env=wrong)
        self.assertTrue(self.accept(self.signed(issued))["single_use"])

    def test_unknown_challenge_rejected(self):
        issued = self.issue()
        signed = self.signed(issued)
        signed["payload"]["review_challenge"] = "a" * 64
        # Resign attacker-chosen challenge to distinguish unregistered vs forged.
        sig = self.signer.sign(reviewer_signing_bytes(signed["payload"]))
        signed["signature_b64url"] = base64.urlsafe_b64encode(sig).decode().rstrip("=")
        with self.assertRaises(ReviewRejected):
            self.accept(signed)
        self.assertTrue(self.accept(self.signed(issued))["single_use"])

    def test_expired_challenge_rejected(self):
        issued = self.issue()
        with self.assertRaises(ReviewRejected):
            self.accept(self.signed(issued), now=self.now + ISSUE_TTL_SECONDS)

    def test_bad_signed_timestamp_rejected_without_consumption(self):
        issued = self.issue()
        signed = self.signed(issued)
        signed["payload"]["issued_at_unix"] = self.now + ISSUE_TTL_SECONDS + 1
        sig = self.signer.sign(reviewer_signing_bytes(signed["payload"]))
        signed["signature_b64url"] = base64.urlsafe_b64encode(sig).decode().rstrip("=")
        with self.assertRaises(ReviewRejected):
            self.accept(signed)
        self.assertTrue(self.accept(self.signed(issued))["single_use"])

    def test_missing_db_does_not_autocreate_during_accept(self):
        with self.assertRaises(ReviewRejected):
            with ReviewChallengeLedger(self.path):
                pass
        self.assertFalse(Path(self.path).exists())

    def test_file_world_permissions_rejected(self):
        self.issue()
        Path(self.path).chmod(0o644)
        with self.assertRaises(ReviewRejected):
            with ReviewChallengeLedger(self.path):
                pass

    def test_file_hardlink_rejected(self):
        self.issue()
        os.link(self.path, str(Path(self.tmp.name) / "linked.sqlite"))
        with self.assertRaises(ReviewRejected):
            with ReviewChallengeLedger(self.path):
                pass

    def test_symlink_and_relative_path_rejected(self):
        self.issue()
        alias = Path(self.tmp.name) / "alias.sqlite"
        alias.symlink_to(self.path)
        for path in (str(alias), "relative.sqlite"):
            with self.subTest(path=path), self.assertRaises(ReviewRejected):
                with ReviewChallengeLedger(path):
                    pass

    def test_insecure_directory_rejected(self):
        Path(self.tmp.name).chmod(0o755)
        with self.assertRaises(ReviewRejected):
            with ReviewChallengeLedger(self.path, create=True):
                pass
        Path(self.tmp.name).chmod(0o700)

    def test_runtime_file_replacement_fails_closed(self):
        issued = self.issue()
        with ReviewChallengeLedger(self.path) as ledger:
            old = Path(self.path).with_suffix(".saved")
            Path(self.path).rename(old)
            Path(self.path).write_bytes(b"different")
            Path(self.path).chmod(0o600)
            with self.assertRaises(ReviewRejected):
                ledger.accept(self.obs, self.signed(issued), self.env, now=self.now + 2)

    def test_parallel_verifier_connections_only_one_accepts(self):
        issued = self.issue()
        envelope = self.signed(issued)
        def worker(_):
            try:
                return self.accept(copy.deepcopy(envelope))["single_use"]
            except ReviewRejected:
                return False
        with ThreadPoolExecutor(max_workers=12) as executor:
            outcomes = list(executor.map(worker, range(16)))
        self.assertEqual(sum(outcomes), 1)

    def test_invalid_observation_prevents_issuance(self):
        self.obs["provider_requests_digest"] = "d" * 64
        with self.assertRaises(ReviewRejected):
            self.issue()

    def test_cli_issue_and_verify_once_without_network_or_leak(self):
        obsfile = Path(self.tmp.name) / "observation.json"
        reviewfile = Path(self.tmp.name) / "review.json"
        obsfile.write_text(json.dumps(self.obs))
        obsfile.chmod(0o600)
        env = dict(os.environ, **self.env)
        env.pop("UPAOI_M3_REVIEW_CHALLENGE", None)
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
        base = [sys.executable, "-m", "nb_orchestrator.cli"]
        args = ["--observation-file", str(obsfile), "--review-ledger-db", self.path]
        issue = subprocess.run(base + ["preflight-review-issue"] + args, env=env,
                               capture_output=True, text=True, check=False)
        self.assertEqual(issue.returncode, 0, issue.stderr)
        challenge = json.loads(issue.stdout)
        reviewfile.write_text(json.dumps(self.signed(challenge)))
        reviewfile.chmod(0o600)
        verify = subprocess.run(base + ["preflight-review-verify-once"] + args +
                                ["--review-file", str(reviewfile)], env=env,
                                capture_output=True, text=True, check=False)
        self.assertEqual(verify.returncode, 0, verify.stderr)
        receipt = json.loads(verify.stdout)
        self.assertTrue(receipt["single_use"])
        self.assertFalse(receipt["release_approved"])
        self.assertNotIn(challenge["challenge"], verify.stdout)
        self.assertNotIn(REPO, verify.stdout)
        replay = subprocess.run(base + ["preflight-review-verify-once"] + args +
                                ["--review-file", str(reviewfile)], env=env,
                                capture_output=True, text=True, check=False)
        self.assertNotEqual(replay.returncode, 0)
        self.assertNotIn(challenge["challenge"], replay.stderr)
        self.assertIn("protected one-time reviewer verification failed", replay.stderr)


if __name__ == "__main__":
    unittest.main()
