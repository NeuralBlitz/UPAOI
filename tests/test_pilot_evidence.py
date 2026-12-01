"""M3.2 evidence-bound preflight: completely offline test implementations."""
from __future__ import annotations

import json
import time
import unittest
import os
import sys
import tempfile
import subprocess
from pathlib import Path

from nb_orchestrator.pilot_evidence import (
    EvidenceRejected, attest_configured_preflight, new_challenge,
    verify_preflight_attestation, verify_configured_attestation,
)
from nb_orchestrator.fixtures import fixture_readers
from cryptography.hazmat.primitives.asymmetric import rsa
import jwt


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.pub = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(cls.private_key.public_key()))
        cls.pub.update({'kid': 'test-kid', 'alg': 'RS256', 'use': 'sig'})

    def setUp(self):
        now = int(time.time())
        claims = {'iss': 'https://test-oidc.example/', 'aud': 'upaoi-internal-alpha',
                  'sub': 'test-operator', 'tenant_id': 'tenant-A', 'jti': 'identifier-SECRET',
                  'iat': now, 'nbf': now-1, 'exp': now+240,
                  'scope': 'github:repository:read notion:page:read'}
        token = jwt.encode(claims, self.private_key, algorithm='RS256',
                           headers={'kid': 'test-kid'})
        self.config = {
            'UPAOI_OIDC_ISSUER': claims['iss'], 'UPAOI_OIDC_AUDIENCE': claims['aud'],
            'UPAOI_OIDC_JWKS_JSON': json.dumps({'keys':[self.pub]}),
            'UPAOI_OIDC_TEST_ACCESS_TOKEN': token, 'UPAOI_TENANT_ID': 'tenant-A',
            'UPAOI_ALLOWED_REPO': 'NeuralBlitz/UPAOI',
            'UPAOI_ALLOWED_NOTION_PAGE': '41325ca4-47c1-81ac-82ae-e167d8fe80fd',
            'UPAOI_GITHUB_TOKEN': 'GH_SECRET_DO_NOT_LOG',
            'UPAOI_NOTION_TOKEN': 'NOTION_SECRET_DO_NOT_LOG',
        }
        self.repo, self.page = fixture_readers(self.config['UPAOI_ALLOWED_REPO'],
                                               self.config['UPAOI_ALLOWED_NOTION_PAGE'])
        self.config["UPAOI_EVIDENCE_KEY_HEX"] = (b"E" * 32).hex()
        self.config["UPAOI_AUDIT_KEY_HEX"] = (b"A" * 32).hex()
        self.challenge = new_challenge()
        self.now = int(time.time())

    def attest(self, **kwargs):
        return attest_configured_preflight(self.config, challenge=self.challenge,
                                           github_reader=self.repo, notion_reader=self.page,
                                           now=kwargs.get("now", self.now))

    def verify(self, obj, **kwargs):
        return verify_preflight_attestation(obj,
                                            signing_key=self.config["UPAOI_EVIDENCE_KEY_HEX"],
                                            challenge=kwargs.get("challenge", self.challenge),
                                            now=kwargs.get("now", self.now),
                                            source_digest=kwargs.get("source_digest", None),
                                            profile_mac=kwargs.get("profile_mac", None))

    def test_verifier_binds_to_local_operator_policy(self):
        attestation = self.attest()
        self.assertTrue(verify_configured_attestation(attestation, self.config,
                                                     challenge=self.challenge,
                                                     now=self.now)['valid'])
        tampered = dict(self.config)
        tampered['UPAOI_ALLOWED_REPO'] = 'NeuralBlitz/Other'
        with self.assertRaises(EvidenceRejected):
            verify_configured_attestation(attestation, tampered,
                                          challenge=self.challenge, now=self.now)
        tampered = dict(self.config)
        tampered['UPAOI_TENANT_ID'] = 'other-tenant'
        with self.assertRaises(EvidenceRejected):
            verify_configured_attestation(attestation, tampered,
                                          challenge=self.challenge, now=self.now)

    def test_positive_bound_receipt_is_not_release_approval(self):
        receipt = self.attest()
        verified = self.verify(receipt, source_digest=receipt["receipt"]["configured_sources_digest"],
                               profile_mac=receipt["profile_mac"])
        self.assertTrue(verified["valid"])
        self.assertFalse(verified["release_approved"])
        self.assertFalse(verified["live_provider_independently_verified"])

    def test_new_challenges_are_random_hex_256_bit(self):
        self.assertNotEqual(new_challenge(), self.challenge)
        self.assertEqual(len(self.challenge), 64)

    def test_bad_or_short_challenge_prevents_provider_calls(self):
        calls = []
        def invoked(_: dict):
            calls.append(1)
            return {}
        with self.assertRaises(EvidenceRejected):
            attest_configured_preflight(self.config, challenge="x", github_reader=invoked,
                                        notion_reader=invoked)
        self.assertEqual(calls, [])

    def test_key_missing_prevents_provider_reads(self):
        self.config.pop("UPAOI_EVIDENCE_KEY_HEX")
        calls = []
        def invoked(_: dict):
            calls.append(1)
            return {}
        with self.assertRaises(EvidenceRejected):
            attest_configured_preflight(self.config, challenge=self.challenge,
                                        github_reader=invoked, notion_reader=invoked)
        self.assertFalse(calls)

    def test_audit_and_evidence_keys_must_not_match(self):
        self.config["UPAOI_AUDIT_KEY_HEX"] = self.config["UPAOI_EVIDENCE_KEY_HEX"]
        with self.assertRaises(EvidenceRejected):
            self.attest()

    def test_tampering_cannot_change_receipt_claim(self):
        envelope = self.attest()
        envelope["receipt"]["configured_sources_digest"] = "a" * 64
        with self.assertRaisesRegex(EvidenceRejected, "signature"):
            self.verify(envelope)

    def test_tampering_extra_fields_denied(self):
        envelope = self.attest()
        envelope["unapproved"] = "extra"
        with self.assertRaises(EvidenceRejected):
            self.verify(envelope)

    def test_wrong_verifier_challenge_denied(self):
        with self.assertRaises(EvidenceRejected):
            self.verify(self.attest(), challenge=new_challenge())

    def test_stale_receipt_denied(self):
        with self.assertRaises(EvidenceRejected):
            self.verify(self.attest(), now=self.now+301)

    def test_future_issued_receipt_denied(self):
        with self.assertRaises(EvidenceRejected):
            self.verify(self.attest(now=self.now+100), now=self.now)

    def test_replayed_receipt_denied_by_source_binding(self):
        with self.assertRaises(EvidenceRejected):
            self.verify(self.attest(), source_digest="f"*64)

    def test_replayed_receipt_denied_by_profile_binding(self):
        with self.assertRaises(EvidenceRejected):
            self.verify(self.attest(), profile_mac="f"*64)

    def test_cannot_sign_invalid_identity_with_bad_jwt(self):
        self.config["UPAOI_OIDC_TEST_ACCESS_TOKEN"] = "this.is.invalid"
        with self.assertRaisesRegex(EvidenceRejected, "preflight"):
            self.attest()

    def test_no_secret_bearer_or_identity_in_receipt(self):
        raw = json.dumps(self.attest())
        for secret in (self.config["UPAOI_OIDC_TEST_ACCESS_TOKEN"],
                       self.config["UPAOI_GITHUB_TOKEN"],
                       self.config["UPAOI_NOTION_TOKEN"],
                       self.config["UPAOI_EVIDENCE_KEY_HEX"],
                       "test-operator", "tenant-A"):
            self.assertNotIn(secret, raw)

    def test_cli_offline_verify_without_external_credentials(self):
        evidence = self.attest()
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'receipt.json'
            file.write_text(json.dumps(evidence))
            env = {**os.environ, **self.config}
            for name in ('UPAOI_GITHUB_TOKEN', 'UPAOI_NOTION_TOKEN',
                         'UPAOI_OIDC_TEST_ACCESS_TOKEN', 'UPAOI_OIDC_JWKS_JSON'):
                env.pop(name)
            args = [sys.executable, '-m', 'nb_orchestrator.cli', 'preflight-verify',
                    '--challenge', self.challenge, '--evidence-file', str(file)]
            ok = subprocess.run(args, env=env, capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertIn('"valid": true', ok.stdout)
            self.assertIn('"release_approved": false', ok.stdout)
            self.assertNotIn('GH_SECRET_DO_NOT_LOG', ok.stdout)
            denied = subprocess.run(args[:4] + [new_challenge()] + args[5:],
                                    env=env, capture_output=True, text=True)
            self.assertNotEqual(denied.returncode, 0)
            self.assertNotIn(self.config['UPAOI_EVIDENCE_KEY_HEX'], denied.stderr)

    def test_cli_attest_does_not_accept_synthetic_fixture(self):
        args = [sys.executable, '-m', 'nb_orchestrator.cli', 'preflight-attest',
                '--challenge', self.challenge, '--fixture']
        r = subprocess.run(args, env=os.environ.copy(), capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('protected live source configuration', r.stderr)

    def test_invalid_receipt_cannot_be_sealed_as_live(self):
        envelope = self.attest()
        envelope["receipt"]["status"] = "SIMULATED_ONLY"
        with self.assertRaises(EvidenceRejected):
            self.verify(envelope)


if __name__ == "__main__":
    unittest.main()
