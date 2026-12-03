"""Enterprise factory DB connection ownership and abort-path regression tests.

All keys and databases here are ephemeral, isolated test fixtures. No provider
calls, network requests, or production credentials are exercised.
"""
from __future__ import annotations

import json
from importlib.metadata import version as distribution_version
import sqlite3
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from nb_orchestrator.enterprise_app import build_app_from_environment
from nb_orchestrator.enterprise_audit import AuditJournal
from nb_orchestrator.enterprise_keysets import PinnedOidcKeyset
from nb_orchestrator.enterprise_quota import QuotaLedger
from nb_orchestrator.store import Store

ISSUER = "https://identity.test.example/"
AUDIENCE = "upaoi-lifecycle-tests"


class EnterpriseResourceOwnershipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(cls.key.public_key()))
        cls.jwk.update({"kid": "lifecycle-only", "use": "sig", "alg": "RS256"})

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.keyset_path = self.base / "keyset.sqlite"
        with PinnedOidcKeyset(self.keyset_path, issuer=ISSUER, audience=AUDIENCE,
                              create=True) as keys:
            keys.initialize(jwks={"keys": [self.jwk]})
        self.config = {
            "UPAOI_OIDC_ISSUER": ISSUER,
            "UPAOI_OIDC_AUDIENCE": AUDIENCE,
            "UPAOI_OIDC_KEYSET_DB": str(self.keyset_path),
            "UPAOI_OIDC_KEYSET_MIN_EPOCH": "1",
            "UPAOI_AUDIT_KEY_HEX": (b"x" * 32).hex(),
            "UPAOI_TENANT_ID": "tenant-test",
            "UPAOI_ALLOWED_REPO": "NeuralBlitz/UPAOI",
            "UPAOI_ALLOWED_NOTION_PAGE": "41325ca4-47c1-81ac-82ae-e167d8fe80fd",
            "UPAOI_EXECUTION_DB": str(self.base / "execution.db"),
            "UPAOI_AUDIT_DB": str(self.base / "audit.db"),
            "UPAOI_ADMISSION_DB": str(self.base / "admission.db"),
        }

    def watch_closures(self, patches: ExitStack, closed: list[str]) -> None:
        for klass, name in ((PinnedOidcKeyset, "keyset"), (AuditJournal, "audit"),
                            (QuotaLedger, "quota"), (Store, "execution")):
            original = klass.close
            def tracked(instance, original=original, name=name):
                closed.append(name)
                return original(instance)
            patches.enter_context(patch.object(klass, "close", tracked))

    def test_context_managed_store_closes_sqlite_connection(self):
        with Store(":memory:") as store:
            self.assertEqual(store.connection.execute("SELECT 1").fetchone(), (1,))
        with self.assertRaises(sqlite3.ProgrammingError):
            store.connection.execute("SELECT 1")

    def test_successful_application_lifespan_closes_all_owned_resources(self):
        closed: list[str] = []
        with ExitStack() as patches:
            self.watch_closures(patches, closed)
            app = build_app_from_environment(self.config)
            self.assertEqual(app.version, distribution_version("neuralblitz-upaoi-mvp"))
            self.assertEqual(closed, [])
            with TestClient(app) as client:
                self.assertEqual(client.get("/health/ready").status_code, 200)
                self.assertEqual(closed, [])
            self.assertEqual(closed, ["execution", "quota", "audit", "keyset"])

    def test_store_context_closes_on_exception(self):
        with self.assertRaisesRegex(RuntimeError, "induced operator exception"):
            with Store(":memory:") as store:
                raise RuntimeError("induced operator exception")
        with self.assertRaises(sqlite3.ProgrammingError):
            store.connection.execute("SELECT 1")

    def test_factory_build_failure_closes_every_acquired_database(self):
        closed: list[str] = []
        with ExitStack() as patches:
            self.watch_closures(patches, closed)
            patches.enter_context(patch("nb_orchestrator.enterprise_app.build_integration_engine",
                                        side_effect=RuntimeError("injected engine failure")))
            with self.assertRaisesRegex(RuntimeError, "injected engine failure"):
                build_app_from_environment(self.config)
        self.assertEqual(closed, ["execution", "quota", "audit", "keyset"])

    def test_factory_http_construction_failure_closes_transferred_stack(self):
        closed: list[str] = []
        with ExitStack() as patches:
            self.watch_closures(patches, closed)
            patches.enter_context(patch("nb_orchestrator.enterprise_app.create_app",
                                        side_effect=RuntimeError("injected app failure")))
            with self.assertRaisesRegex(RuntimeError, "injected app failure"):
                build_app_from_environment(self.config)
        self.assertEqual(closed, ["execution", "quota", "audit", "keyset"])

    def test_quota_constructor_failure_closes_audit_and_identity_keyset(self):
        closed: list[str] = []
        with ExitStack() as patches:
            self.watch_closures(patches, closed)
            patches.enter_context(patch("nb_orchestrator.enterprise_app.QuotaLedger",
                                        side_effect=RuntimeError("injected quota failure")))
            with self.assertRaisesRegex(RuntimeError, "injected quota failure"):
                build_app_from_environment(self.config)
        self.assertEqual(closed, ["audit", "keyset"])

    def test_static_jwks_mode_still_cleans_up_on_factory_failure(self):
        closed: list[str] = []
        config = dict(self.config)
        config.pop("UPAOI_OIDC_KEYSET_DB")
        config["UPAOI_OIDC_JWKS_JSON"] = json.dumps({"keys": [self.jwk]})
        with ExitStack() as patches:
            self.watch_closures(patches, closed)
            patches.enter_context(patch("nb_orchestrator.enterprise_app.build_integration_engine",
                                        side_effect=RuntimeError("injected static failure")))
            with self.assertRaisesRegex(RuntimeError, "injected static failure"):
                build_app_from_environment(config)
        self.assertEqual(closed, ["execution", "quota", "audit"])


if __name__ == "__main__":
    unittest.main()
