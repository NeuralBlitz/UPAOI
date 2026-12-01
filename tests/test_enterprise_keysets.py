"""M3.4 managed OIDC public keyset rotations, revocation and rollback controls."""
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from nb_orchestrator.enterprise_auth import AuthenticationDenied
from nb_orchestrator.enterprise_keysets import KeysetRejected, PinnedOidcKeyset

ISSUER = "https://identity.staging.example/"
AUDIENCE = "upaoi-alpha"


class ManagedKeysetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keys = [rsa.generate_private_key(public_exponent=65537, key_size=2048)
                    for _ in range(3)]
        cls.jwks = []
        for i, key in enumerate(cls.keys):
            jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
            jwk.update({"kid": f"staging-{i}", "alg": "RS256", "use": "sig"})
            cls.jwks.append(jwk)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "operator.sqlite"
        self.now = int(time.time())

    def store(self, *, create=True, minimum_epoch=1):
        return PinnedOidcKeyset(self.path, issuer=ISSUER, audience=AUDIENCE,
                                create=create, minimum_epoch=minimum_epoch)

    def token(self, index):
        return jwt.encode({"iss": ISSUER, "aud": AUDIENCE, "sub": "alice",
                           "tenant_id": "tenant-a", "scope": "data:read",
                           "iat": self.now, "nbf": self.now-1, "exp": self.now+300,
                           "jti": f"session-{index}"}, self.keys[index],
                          algorithm="RS256", headers={"kid": f"staging-{index}"})

    def test_initialization_and_new_process_read(self):
        with self.store() as ctl:
            self.assertEqual(ctl.initialize(jwks={"keys": [self.jwks[0]]})["epoch"], 1)
            self.assertEqual(ctl.verify(self.token(0)).subject, "alice")
        with self.store(create=False) as observer:
            self.assertEqual(observer.verify(self.token(0)).tenant_id, "tenant-a")
            self.assertEqual(observer.snapshot()["epoch"], 1)

    def test_safe_two_stage_rollover_and_old_key_revocation(self):
        with self.store() as admin:
            admin.initialize(jwks={"keys": [self.jwks[0]]})
            with self.store(create=False) as worker:
                admin.rotate(jwks={"keys": [self.jwks[0], self.jwks[1]]},
                             expected_epoch=1, new_epoch=2)
                self.assertEqual(worker.verify(self.token(0)).subject, "alice")
                self.assertEqual(worker.verify(self.token(1)).subject, "alice")
                admin.rotate(jwks={"keys": [self.jwks[1]]}, expected_epoch=2, new_epoch=3)
                self.assertEqual(worker.verify(self.token(1)).subject, "alice")
                with self.assertRaises(AuthenticationDenied):
                    worker.verify(self.token(0))

    def test_stale_operator_update_denied(self):
        with self.store() as admin:
            admin.initialize(jwks={"keys": [self.jwks[0]]})
            admin.rotate(jwks={"keys": [self.jwks[0], self.jwks[1]]},
                         expected_epoch=1, new_epoch=2)
            with self.assertRaises(KeysetRejected):
                admin.rotate(jwks={"keys": [self.jwks[1]]}, expected_epoch=1, new_epoch=2)
            self.assertEqual(admin.snapshot()["epoch"], 2)

    def test_reuse_kid_with_changed_key_material_denied(self):
        other = dict(self.jwks[1], kid="staging-0")
        with self.store() as admin:
            admin.initialize(jwks={"keys": [self.jwks[0]]})
            with self.assertRaises(KeysetRejected):
                admin.rotate(jwks={"keys": [other]}, expected_epoch=1, new_epoch=2)
            self.assertEqual(admin.snapshot()["epoch"], 1)

    def test_emergency_revoke_all_keys(self):
        with self.store() as admin:
            admin.initialize(jwks={"keys": [self.jwks[0]]})
            with self.assertRaises(KeysetRejected):
                admin.rotate(jwks={"keys": [self.jwks[1]]}, expected_epoch=1, new_epoch=2)
            admin.rotate(jwks={"keys": [self.jwks[1]]}, expected_epoch=1,
                         new_epoch=2, emergency_revoke=True)
            self.assertEqual(admin.verify(self.token(1)).subject, "alice")
            with self.assertRaises(AuthenticationDenied):
                admin.verify(self.token(0))

    def test_corrupted_or_replaced_keyset_is_denied(self):
        with self.store() as admin:
            admin.initialize(jwks={"keys": [self.jwks[0]]})
            admin.db.execute("UPDATE trusted_jwks SET digest='0' WHERE singleton=1")
            with self.assertRaises(KeysetRejected):
                admin.verify(self.token(0))

    def test_epoch_floor_detects_restore_to_older_snapshot(self):
        with self.store() as admin:
            admin.initialize(jwks={"keys": [self.jwks[0]]})
            admin.rotate(jwks={"keys": [self.jwks[0], self.jwks[1]]},
                         expected_epoch=1, new_epoch=2)
        with self.assertRaises(KeysetRejected):
            self.store(create=False, minimum_epoch=3)

    def test_missing_path_not_autocreated_by_verifier(self):
        with self.assertRaises(KeysetRejected):
            self.store(create=False)
        self.assertFalse(self.path.exists())

    def test_no_symlinks_or_world_readable_keysets(self):
        target = Path(self.temp.name) / "other.db"
        target.touch(mode=0o600)
        self.path.symlink_to(target)
        with self.assertRaises(KeysetRejected):
            self.store()
        self.path.unlink()
        self.path.touch(mode=0o644)
        self.path.chmod(0o644)
        with self.assertRaises(KeysetRejected):
            self.store()

    def test_issuer_or_audience_mismatch_denied(self):
        with self.store() as admin:
            admin.initialize(jwks={"keys": [self.jwks[0]]})
        with self.assertRaises(KeysetRejected):
            PinnedOidcKeyset(self.path, issuer="https://attacker.test/", audience=AUDIENCE)

    def test_only_public_rsa_keys_of_sufficient_size(self):
        weak = rsa.generate_private_key(public_exponent=65537, key_size=1024)
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(weak.public_key()))
        jwk.update({"kid":"weak","alg":"RS256"})
        with self.store() as admin:
            with self.assertRaises(KeysetRejected):
                admin.initialize(jwks={"keys": [jwk]})
            compromised = dict(self.jwks[0], d="secret")
            with self.assertRaises(KeysetRejected):
                admin.initialize(jwks={"keys": [compromised]})


    def test_gateway_reads_rotated_store_and_blocks_retired_key(self):
        from fastapi.testclient import TestClient
        from nb_orchestrator.enterprise_app import build_app_from_environment
        with self.store() as admin:
            admin.initialize(jwks={"keys": [self.jwks[0]]})
            env = {"UPAOI_OIDC_ISSUER": ISSUER, "UPAOI_OIDC_AUDIENCE": AUDIENCE,
                   "UPAOI_OIDC_KEYSET_DB": str(self.path),
                   "UPAOI_OIDC_KEYSET_MIN_EPOCH": "1",
                   "UPAOI_AUDIT_KEY_HEX": (b"A" * 32).hex(),
                   "UPAOI_TENANT_ID": "tenant-a", "UPAOI_ALLOWED_REPO": "NeuralBlitz/UPAOI",
                   "UPAOI_ALLOWED_NOTION_PAGE": "41325ca4-47c1-81ac-82ae-e167d8fe80fd",
                   "UPAOI_EXECUTION_DB": str(Path(self.temp.name)/"execution.sqlite"),
                   "UPAOI_AUDIT_DB": str(Path(self.temp.name)/"audit.sqlite"),
                   "UPAOI_ADMISSION_DB": str(Path(self.temp.name)/"admission.sqlite")}
            app = build_app_from_environment(env)
            with TestClient(app) as client:
                def status(token):
                    return client.post("/v1/runs", json={"workflow_key": "not-authorized",
                                    "request_id": "test"},
                                    headers={"Authorization": "Bearer " + token}).status_code
                self.assertEqual(status(self.token(0)), 403)
                admin.rotate(jwks={"keys": [self.jwks[0], self.jwks[1]]},
                             expected_epoch=1, new_epoch=2)
                self.assertEqual(status(self.token(0)), 403)
                self.assertEqual(status(self.token(1)), 403)
                admin.rotate(jwks={"keys": [self.jwks[1]]}, expected_epoch=2, new_epoch=3)
                self.assertEqual(status(self.token(0)), 401)
                self.assertEqual(status(self.token(1)), 403)

    def test_corrupt_runtime_keyset_fails_readiness_and_http_admission(self):
        from fastapi.testclient import TestClient
        from nb_orchestrator.enterprise_app import build_app_from_environment
        with self.store() as admin:
            admin.initialize(jwks={"keys": [self.jwks[0]]})
            env = {"UPAOI_OIDC_ISSUER": ISSUER, "UPAOI_OIDC_AUDIENCE": AUDIENCE,
                   "UPAOI_OIDC_KEYSET_DB": str(self.path),
                   "UPAOI_AUDIT_KEY_HEX": (b"A" * 32).hex(),
                   "UPAOI_TENANT_ID": "tenant-a", "UPAOI_ALLOWED_REPO": "NeuralBlitz/UPAOI",
                   "UPAOI_ALLOWED_NOTION_PAGE": "41325ca4-47c1-81ac-82ae-e167d8fe80fd",
                   "UPAOI_EXECUTION_DB": str(Path(self.temp.name)/"ex.sqlite"),
                   "UPAOI_AUDIT_DB": str(Path(self.temp.name)/"au.sqlite"),
                   "UPAOI_ADMISSION_DB": str(Path(self.temp.name)/"ad.sqlite")}
            app = build_app_from_environment(env)
            with TestClient(app) as client:
                self.assertEqual(client.get("/health/ready").status_code, 200)
                admin.db.execute("UPDATE trusted_jwks SET digest='changed' WHERE singleton=1")
                self.assertEqual(client.get("/health/ready").status_code, 503)
                result = client.post("/v1/runs", json={"workflow_key": "source-inventory",
                                      "request_id": "blocked"},
                                     headers={"Authorization": "Bearer " + self.token(0)})
                self.assertEqual(result.status_code, 503)
                self.assertEqual(result.json()["detail"], "identity verifier unavailable")

    def test_app_keyset_alias_with_audit_db_rejected(self):
        from nb_orchestrator.enterprise_app import _validate_storage_paths
        with self.assertRaises(ValueError):
            _validate_storage_paths([str(self.path), str(self.path)])

    def test_replaced_file_detected_for_running_worker(self):
        with self.store() as admin:
            admin.initialize(jwks={"keys": [self.jwks[0]]})
            os.replace(self.path, str(Path(self.temp.name) / "archived.sqlite"))
            self.path.touch(mode=0o600)
            with self.assertRaises(KeysetRejected):
                admin.verify(self.token(0))

    def test_file_perms(self):
        with self.store() as admin:
            admin.initialize(jwks={"keys": [self.jwks[0]]})
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        raw = self.path.read_bytes()
        self.assertNotIn(self.token(0).encode(), raw)

if __name__ == '__main__':
    unittest.main()
