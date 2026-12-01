"""M3.6 offline signed-reviewer handoff; all receipts and logs are synthetic."""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

from nb_orchestrator.pilot_reconciliation import (
    OBSERVATION_SCHEMA, OBSERVATION_STATUS, REVIEW_SCHEMA, SIGNED_SCHEMA,
    ReviewRejected, read_private_evidence_json, reviewer_signing_bytes,
    verify_reviewer_attestation,
)

NOW = 1796130000
PAGE = "41325ca4-47c1-81ac-82ae-e167d8fe80fd"
REPO = "NeuralBlitz/UPAOI"
KID = "staging-independent-reviewer"
EXPECTED = (("github", "repository.get", "ABCD:1234:ABCD:0001"),
            ("notion", "page.get", "aaaaaaaa-1111-2222-3333-444444444444"),
            ("notion", "blocks.children.get", "bbbbbbbb-1111-2222-3333-444444444444"))


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(raw.encode()).hexdigest()


class IndependentReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.signer = Ed25519PrivateKey.generate()
        pub = cls.signer.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw)
        cls.pub_b64 = base64.b64encode(pub).decode()

    def setUp(self):
        self.sources = digest({"repo": REPO, "page": PAGE})
        self.observed = [{"provider": p, "operation": o, "provider_request_id": rid}
                         for p, o, rid in EXPECTED]
        self.observation = {
            "schema": OBSERVATION_SCHEMA,
            "status": OBSERVATION_STATUS,
            "identity_claims_verified": True,
            "configured_sources_digest": self.sources,
            "captured_at_unix": NOW - 60,
            "provider_requests": self.observed,
            "provider_requests_digest": digest(self.observed),
            "network_log_independently_reconciled": False,
            "release_approved": False,
        }
        self.env = {
            "UPAOI_ALLOWED_REPO": REPO,
            "UPAOI_ALLOWED_NOTION_PAGE": PAGE,
            "UPAOI_M3_REVIEWER_KID": KID,
            "UPAOI_M3_REVIEW_CHALLENGE": "b" * 64,
            "UPAOI_M3_REVIEWER_ED25519_PUBLIC_KEY_B64": self.pub_b64,
        }
        self.report = self.make_report()

    def make_report(self):
        return {
            "schema": REVIEW_SCHEMA,
            "reviewer_key_id": KID,
            "review_challenge": "b" * 64,
            "issued_at_unix": NOW - 30,
            "expires_at_unix": NOW + 600,
            "observation_sha256": digest(self.observation),
            "configured_sources_digest": self.sources,
            "provider_records": [
                {"provider": p, "operation": o, "provider_request_id": rid,
                 "observed_at_unix": NOW - 40, "http_method": "GET", "http_status": 200,
                 "log_source": "provider_admin_export", "log_record_sha256": "c" * 64}
                for p, o, rid in EXPECTED],
            "reviewer_assertion": "RECORD_MATCH_ASSERTED_NOT_PROVEN",
        }

    def signed(self, payload=None, signer=None):
        value = payload if payload is not None else self.report
        key = signer if signer is not None else self.signer
        sig = key.sign(reviewer_signing_bytes(value))
        return {"schema": SIGNED_SCHEMA, "payload": value,
                "signature_b64url": base64.urlsafe_b64encode(sig).decode().rstrip("=")}

    def verify(self, envelope=None, observation=None, env=None, *, now=NOW):
        return verify_reviewer_attestation(
            observation if observation is not None else self.observation,
            envelope if envelope is not None else self.signed(),
            env if env is not None else self.env, now=now)

    def test_signed_review_matches_all_three_and_never_approves_release(self):
        output = self.verify()
        self.assertTrue(output["reviewer_signature_verified"])
        self.assertEqual(output["asserted_records_matched"], 3)
        self.assertEqual(output["status"], "REVIEWER_ASSERTION_VERIFIED_PENDING_EXTERNAL_AUDIT")
        self.assertFalse(output["provider_logs_directly_accessed"])
        self.assertFalse(output["provider_log_authenticity_independently_established"])
        self.assertFalse(output["single_use"])
        self.assertFalse(output["release_approved"])
        serialized = json.dumps(output)
        self.assertNotIn(REPO, serialized)
        self.assertNotIn(PAGE, serialized)
        self.assertNotIn("ABCD:1234", serialized)
        self.assertNotIn(KID, serialized)

    def test_tampered_signed_record_fails(self):
        signed = self.signed()
        signed["payload"]["provider_records"][0]["provider_request_id"] = "XXXX:1234:ABCD:0001"
        with self.assertRaises(ReviewRejected):
            self.verify(signed)

    def test_unknown_signer_rejected(self):
        with self.assertRaises(ReviewRejected):
            self.verify(self.signed(signer=Ed25519PrivateKey.generate()))

    def test_reviewer_key_id_is_pinned(self):
        self.report["reviewer_key_id"] = "other-reviewer"
        with self.assertRaises(ReviewRejected):
            self.verify(self.signed())

    def test_fresh_challenge_is_required(self):
        self.report["review_challenge"] = "a" * 64
        with self.assertRaises(ReviewRejected):
            self.verify(self.signed())

    def test_protected_sources_not_controlled_by_observation(self):
        env = dict(self.env, UPAOI_ALLOWED_REPO="Elsewhere/Oops")
        with self.assertRaises(ReviewRejected):
            self.verify(env=env)

    def test_unsigned_receipt_content_modified(self):
        self.observation["captured_at_unix"] -= 1
        with self.assertRaises(ReviewRejected):
            self.verify()

    def test_observation_digest_modified(self):
        self.observation["provider_requests_digest"] = "0" * 64
        self.report = self.make_report()
        with self.assertRaises(ReviewRejected):
            self.verify(self.signed())

    def test_observation_expired(self):
        self.observation["captured_at_unix"] = NOW - 8 * 86400
        self.report = self.make_report()
        with self.assertRaises(ReviewRejected):
            self.verify()

    def test_expired_or_overlong_review(self):
        for expires, now in [(NOW-1, NOW), (NOW+90000, NOW), (NOW+600, NOW+601)]:
            with self.subTest(expires=expires, now=now):
                self.report["expires_at_unix"] = expires
                with self.assertRaises(ReviewRejected):
                    self.verify(now=now)

    def test_duplicate_provider_records_rejected(self):
        self.report["provider_records"][2] = dict(self.report["provider_records"][0])
        with self.assertRaises(ReviewRejected):
            self.verify()

    def test_missing_record_rejected(self):
        self.report["provider_records"].pop()
        with self.assertRaises(ReviewRejected):
            self.verify()

    def test_wrong_http_status_or_method_rejected(self):
        for k, v in [("http_status", 201), ("http_status", True), ("http_method", "POST")]:
            with self.subTest(field=k, value=v):
                self.report["provider_records"][0][k] = v
                with self.assertRaises(ReviewRejected):
                    self.verify()
                self.report = self.make_report()

    def test_timestamp_skew_rejected(self):
        self.report["provider_records"][1]["observed_at_unix"] = NOW + 700
        with self.assertRaises(ReviewRejected):
            self.verify()

    def test_untrusted_log_source_rejected(self):
        self.report["provider_records"][0]["log_source"] = "client_generated_response"
        with self.assertRaises(ReviewRejected):
            self.verify()

    def test_forged_review_claim_rejected(self):
        self.report["reviewer_assertion"] = "RELEASE_APPROVED"
        with self.assertRaises(ReviewRejected):
            self.verify()

    def test_unknown_field_rejected(self):
        self.report["extra"] = "unreviewed"
        with self.assertRaises(ReviewRejected):
            self.verify()

    def test_invalid_public_key_rejected(self):
        env = dict(self.env, UPAOI_M3_REVIEWER_ED25519_PUBLIC_KEY_B64="bad")
        with self.assertRaises(ReviewRejected):
            self.verify(env=env)

    def test_duplicate_observed_ids_rejected(self):
        self.observed[2]["provider_request_id"] = self.observed[1]["provider_request_id"]
        self.observation["provider_requests_digest"] = digest(self.observed)
        self.report = self.make_report()
        with self.assertRaises(ReviewRejected):
            self.verify()

    def test_conflicting_json_keys_rejected_by_reader(self):
        with tempfile.TemporaryDirectory() as dirname:
            path = Path(dirname) / "review.json"
            path.write_text('{"schema":"a","schema":"b"}')
            path.chmod(0o600)
            with self.assertRaises(ReviewRejected):
                read_private_evidence_json(str(path))

    def test_world_readable_file_and_symlink_denied(self):
        with tempfile.TemporaryDirectory() as dirname:
            path = Path(dirname) / "review.json"
            path.write_text('{}')
            path.chmod(0o644)
            with self.assertRaises(ReviewRejected):
                read_private_evidence_json(str(path))
            path.chmod(0o600)
            link = Path(dirname) / "symlink.json"
            link.symlink_to(path)
            with self.assertRaises(ReviewRejected):
                read_private_evidence_json(str(link))

    def test_cli_is_offline_and_emits_only_safe_digest_summary(self):
        with tempfile.TemporaryDirectory() as dirname:
            observation = Path(dirname) / "observation.json"
            reviewer = Path(dirname) / "reviewer.json"
            observation.write_text(json.dumps(self.observation))
            reviewer.write_text(json.dumps(self.signed()))
            observation.chmod(0o600)
            reviewer.chmod(0o600)
            env = dict(os.environ, **self.env, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
            cmd = [sys.executable, "-m", "nb_orchestrator.cli", "preflight-reconcile",
                   "--observation-file", str(observation), "--review-file", str(reviewer)]
            # Here we cannot pass frozen NOW through CLI; it uses actual clock, so
            # response is expected to reject stale synthetic timestamps safely.
            proc = subprocess.run(cmd, env=env, capture_output=True, text=True, check=False)
            self.assertNotEqual(proc.returncode, 0)
            self.assertNotIn(REPO, proc.stderr)
            self.assertNotIn("ABCD:1234", proc.stderr)
            self.assertIn("offline reviewer evidence rejected", proc.stderr)

    def test_cli_real_time_success_is_still_not_release_approval(self):
        import time
        current = int(time.time())
        self.observation["captured_at_unix"] = current - 60
        self.report = self.make_report()
        self.report["issued_at_unix"] = current - 20
        self.report["expires_at_unix"] = current + 300
        self.report["provider_records"] = [dict(row, observed_at_unix=current - 40)
                                           for row in self.report["provider_records"]]
        self.report["observation_sha256"] = digest(self.observation)
        with tempfile.TemporaryDirectory() as dirname:
            observation = Path(dirname) / "observation.json"
            reviewer = Path(dirname) / "reviewer.json"
            observation.write_text(json.dumps(self.observation))
            reviewer.write_text(json.dumps(self.signed()))
            observation.chmod(0o600)
            reviewer.chmod(0o600)
            env = dict(os.environ, **self.env, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
            proc = subprocess.run(
                [sys.executable, "-m", "nb_orchestrator.cli", "preflight-reconcile",
                 "--observation-file", str(observation), "--review-file", str(reviewer)],
                env=env, capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            output = json.loads(proc.stdout)
            self.assertEqual(output["asserted_records_matched"], 3)
            self.assertFalse(output["release_approved"])
            self.assertFalse(output["provider_logs_directly_accessed"])
            self.assertNotIn("ABCD:1234", proc.stdout)
            self.assertNotIn("NeuralBlitz/UPAOI", proc.stdout)


if __name__ == "__main__":
    unittest.main()
