"""M3.8 external checkpoint protocol: synthetic reviewer records, no network."""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from nb_orchestrator.pilot_review_anchor import (
    CHECKPOINT_SCHEMA, SNAPSHOT_SCHEMA, MAX_AGE, checkpoint_signing_bytes,
    snapshot_review_ledger, verify_signed_checkpoint,
)
from nb_orchestrator.pilot_reconciliation import ReviewRejected
from nb_orchestrator.pilot_review_ledger import ReviewChallengeLedger

REPO = "NeuralBlitz/UPAOI"
PAGE = "41325ca4-47c1-81ac-82ae-e167d8fe80fd"


class ReviewAnchorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = str(Path(self.tmp.name) / "review.sqlite")
        self.now = int(time.time())
        self.signer = Ed25519PrivateKey.generate()  # synthetic external signer
        self.public = self.signer.public_key().public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw)
        self.env = {
            "UPAOI_M3_REVIEW_ANCHOR_KID": "external-checkpoint-reviewer",
            "UPAOI_M3_REVIEW_ANCHOR_LEDGER_LABEL": "staging-review-ledger",
            "UPAOI_M3_REVIEW_ANCHOR_ED25519_PUBLIC_KEY_B64": base64.b64encode(self.public).decode(),
            "UPAOI_M3_REVIEW_ANCHOR_MIN_ACCEPTED": "0",
        }
        with ReviewChallengeLedger(self.db, create=True) as db:
            self._insert(db, 1, accepted=True)

    def _insert(self, db, index, *, accepted=False):
        challenge = f"{index:064x}"
        db.connection.execute(
            "INSERT INTO reviewer_challenges (challenge, issued_at, expires_at, "
            "observation_digest, source_digest, reviewer_key_id, reviewer_public_sha256, "
            "consumed_at, review_digest) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (challenge, self.now - 100, self.now + 1700, "a" * 64, "b" * 64,
             "staging-reviewer", "c" * 64, self.now if accepted else None,
             "d" * 64 if accepted else None))

    def _signed(self, snapshot=None):
        if snapshot is None:
            snapshot = snapshot_review_ledger(self.db)
        payload = {"schema": SNAPSHOT_SCHEMA,
                   "checkpoint_nonce": "e" * 64,
                   "key_id": self.env["UPAOI_M3_REVIEW_ANCHOR_KID"],
                   "ledger_label": self.env["UPAOI_M3_REVIEW_ANCHOR_LEDGER_LABEL"],
                   "issued_at_unix": self.now - 5,
                   "expires_at_unix": self.now + 600,
                   "snapshot": snapshot}
        signature = self.signer.sign(checkpoint_signing_bytes(payload))
        return {"schema": CHECKPOINT_SCHEMA, "payload": payload,
                "signature_b64url": base64.urlsafe_b64encode(signature).decode().rstrip("=")}

    def test_checkpoint_accepts_matching_ledger_and_no_release_authority(self):
        actual = snapshot_review_ledger(self.db)
        self.assertEqual((actual["issued_count"], actual["accepted_count"]), (1, 1))
        result = verify_signed_checkpoint(self.db, self._signed(), self.env, now=self.now)
        self.assertTrue(result["checkpoint_signature_verified"])
        self.assertTrue(result["ledger_exact_state_verified"])
        self.assertFalse(result["external_retention_independently_proven"])
        self.assertFalse(result["distributed_single_use_proven"])
        self.assertFalse(result["release_approved"])
        for secret in (REPO, PAGE, "staging-reviewer", "external-checkpoint-reviewer", "00000001"):
            self.assertNotIn(secret, json.dumps(result))

    def test_added_challenge_invalidates_prior_signed_snapshot(self):
        signed = self._signed()
        with ReviewChallengeLedger(self.db) as db:
            self._insert(db, 2)
        with self.assertRaises(ReviewRejected):
            verify_signed_checkpoint(self.db, signed, self.env, now=self.now)

    def test_changed_consumption_invalidates_signed_snapshot(self):
        with ReviewChallengeLedger(self.db) as db:
            self._insert(db, 2)
        signed = self._signed()
        with ReviewChallengeLedger(self.db) as db:
            db.connection.execute(
                "UPDATE reviewer_challenges SET consumed_at=?, review_digest=? "
                "WHERE challenge=?", (self.now, "f" * 64, f"{2:064x}"))
        with self.assertRaises(ReviewRejected):
            verify_signed_checkpoint(self.db, signed, self.env, now=self.now)

    def test_reverted_database_detected_by_high_water(self):
        """Earlier valid signed checkpoints cannot bypass pinned accepted floor."""
        before = self._signed()  # accepted_count=1, authentic old checkpoint
        with ReviewChallengeLedger(self.db) as db:
            self._insert(db, 2, accepted=True)
        after = self._signed()  # count=2, operator retains after independently
        env = dict(self.env, UPAOI_M3_REVIEW_ANCHOR_MIN_ACCEPTED="2")
        self.assertTrue(verify_signed_checkpoint(self.db, after, env, now=self.now)["ledger_exact_state_verified"])
        # Simulate rollback to earlier state while old signed checkpoint remains valid.
        with ReviewChallengeLedger(self.db) as db:
            db.connection.execute("DELETE FROM reviewer_challenges WHERE challenge=?", (f"{2:064x}",))
        with self.assertRaises(ReviewRejected):
            verify_signed_checkpoint(self.db, after, env, now=self.now)
        with self.assertRaises(ReviewRejected):
            verify_signed_checkpoint(self.db, before, env, now=self.now)
        # An incorrectly pinned floor=1 permits replay of the earlier checkpoint.
        # This is an explicit deployment limitation, not a tested security guarantee.
        self.assertTrue(verify_signed_checkpoint(self.db, before, self.env, now=self.now)["ledger_exact_state_verified"])

    def test_signed_snapshot_tampering_and_wrong_signer_rejected(self):
        signed = self._signed()
        signed["payload"]["snapshot"]["issued_count"] = 2
        with self.assertRaises(ReviewRejected):
            verify_signed_checkpoint(self.db, signed, self.env, now=self.now)
        signed = self._signed()
        other = Ed25519PrivateKey.generate().public_key().public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw)
        env = dict(self.env, UPAOI_M3_REVIEW_ANCHOR_ED25519_PUBLIC_KEY_B64=base64.b64encode(other).decode())
        with self.assertRaises(ReviewRejected):
            verify_signed_checkpoint(self.db, signed, env, now=self.now)

    def test_missing_policy_and_malformed_floor_rejected(self):
        signed = self._signed()
        for key in self.env:
            with self.subTest(key=key), self.assertRaises(ReviewRejected):
                verify_signed_checkpoint(self.db, signed, {k:v for k,v in self.env.items() if k!=key}, now=self.now)
        for bad in ("-1", "00", "1e3", "999999999", " ", "True"):
            with self.subTest(bad=bad), self.assertRaises(ReviewRejected):
                verify_signed_checkpoint(self.db, signed,
                    dict(self.env, UPAOI_M3_REVIEW_ANCHOR_MIN_ACCEPTED=bad), now=self.now)

    def test_signed_label_key_id_and_nonce_binding(self):
        signed = self._signed()
        for key, change in (("UPAOI_M3_REVIEW_ANCHOR_KID", "other-checkpoint-key"),
                            ("UPAOI_M3_REVIEW_ANCHOR_LEDGER_LABEL", "different-ledger")):
            with self.subTest(key=key), self.assertRaises(ReviewRejected):
                verify_signed_checkpoint(self.db, signed, dict(self.env, **{key:change}), now=self.now)
        signed["payload"]["checkpoint_nonce"] = "not-a-nonce"
        with self.assertRaises(ReviewRejected):
            verify_signed_checkpoint(self.db, signed, self.env, now=self.now)

    def test_expiry_and_future_signature_rejected(self):
        signed = self._signed()
        with self.assertRaises(ReviewRejected):
            verify_signed_checkpoint(self.db, signed, self.env, now=self.now + 601)
        with self.assertRaises(ReviewRejected):
            verify_signed_checkpoint(self.db, signed, self.env, now=self.now - 70)
        signed["payload"]["expires_at_unix"] = self.now + MAX_AGE + 1
        with self.assertRaises(ReviewRejected):
            verify_signed_checkpoint(self.db, signed, self.env, now=self.now)

    def test_missing_unsafe_and_corrupted_ledger_rejected(self):
        signed = self._signed()
        Path(self.db).chmod(0o644)
        with self.assertRaises(ReviewRejected):
            verify_signed_checkpoint(self.db, signed, self.env, now=self.now)
        Path(self.db).chmod(0o600)
        with ReviewChallengeLedger(self.db) as db:
            db.connection.execute("UPDATE reviewer_challenges SET review_digest='invalid' WHERE challenge=?", (f"{1:064x}",))
        with self.assertRaises(ReviewRejected):
            snapshot_review_ledger(self.db)
        Path(self.db).unlink()
        with self.assertRaises(ReviewRejected):
            verify_signed_checkpoint(self.db, signed, self.env, now=self.now)

    def test_invalid_checkpoint_schema_and_extra_fields_rejected(self):
        cases = []
        signed = self._signed()
        signed["unexpected"] = "do-not-trust"
        cases.append(signed)
        signed = self._signed()
        signed["payload"]["snapshot"]["unexpected"] = 1
        cases.append(signed)
        signed = self._signed()
        signed["payload"]["snapshot"]["accepted_count"] = True
        cases.append(signed)
        for case in cases:
            with self.assertRaises(ReviewRejected):
                verify_signed_checkpoint(self.db, case, self.env, now=self.now)

    def test_raw_challenges_are_never_exported(self):
        snap = snapshot_review_ledger(self.db)
        self.assertNotIn(f"{1:064x}", json.dumps(snap))
        self.assertRegex(snap["ledger_rows_sha256"], r"^[0-9a-f]{64}$")

    def test_cli_snapshot_and_signature_check_in_private_files(self):
        checkpoint = Path(self.tmp.name) / "external-checkpoint.json"
        checkpoint.write_text(json.dumps(self._signed()), encoding="utf-8")
        checkpoint.chmod(0o600)
        env = dict(os.environ, **self.env)
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
        base = [sys.executable, "-m", "nb_orchestrator.cli"]
        snap = subprocess.run(base + ["preflight-review-ledger-snapshot", "--review-ledger-db", self.db],
                              text=True, capture_output=True, env=env)
        self.assertEqual(snap.returncode, 0, snap.stderr)
        self.assertEqual(json.loads(snap.stdout)["accepted_count"], 1)
        verify = subprocess.run(base + ["preflight-review-checkpoint-verify", "--review-ledger-db", self.db,
                     "--review-anchor-file", str(checkpoint)], text=True,capture_output=True,env=env)
        self.assertEqual(verify.returncode, 0, verify.stderr)
        self.assertTrue(json.loads(verify.stdout)["checkpoint_signature_verified"])
        self.assertNotIn(self.env["UPAOI_M3_REVIEW_ANCHOR_LEDGER_LABEL"], verify.stdout)
        self.assertNotIn(f"{1:064x}", verify.stdout)
        replay = subprocess.run(base + ["preflight-review-checkpoint-verify", "--review-ledger-db", self.db,
                     "--review-anchor-file", str(checkpoint),"--fixture"], text=True,capture_output=True,env=env)
        self.assertNotEqual(replay.returncode, 0)


if __name__ == "__main__":
    unittest.main()
