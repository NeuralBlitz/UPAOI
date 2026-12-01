"""Verifier-owned M3.3 one-time evidence: local/offline adversarial tests."""
from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from nb_orchestrator.fixtures import fixture_readers
from nb_orchestrator.pilot_challenges import (
    ChallengeLedger, issue_configured_challenge, verify_registered_attestation)
from nb_orchestrator.pilot_evidence import EvidenceRejected, attest_configured_preflight


class ChallengeLedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(cls.private.public_key()))
        cls.public.update({'kid':'key-for-test','alg':'RS256','use':'sig'})

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'verifier.sqlite'
        self.now = int(time.time())
        claims = {'iss':'https://oidc.example/','aud':'upaoi-internal-alpha',
                  'sub':'operator-1','tenant_id':'tenant-test', 'jti':'test-token-jti',
                  'iat':self.now,'nbf':self.now-1,'exp':self.now+240,
                  'scope':'github:repository:read notion:page:read'}
        token = jwt.encode(claims, self.private, algorithm='RS256',headers={'kid':'key-for-test'})
        self.config = {
            'UPAOI_OIDC_ISSUER':claims['iss'],'UPAOI_OIDC_AUDIENCE':claims['aud'],
            'UPAOI_OIDC_JWKS_JSON':json.dumps({'keys':[self.public]}),
            'UPAOI_OIDC_TEST_ACCESS_TOKEN':token,'UPAOI_TENANT_ID':claims['tenant_id'],
            'UPAOI_ALLOWED_REPO':'NeuralBlitz/UPAOI',
            'UPAOI_ALLOWED_NOTION_PAGE':'41325ca4-47c1-81ac-82ae-e167d8fe80fd',
            'UPAOI_GITHUB_TOKEN':'DO_NOT_LEAK_GITHUB','UPAOI_NOTION_TOKEN':'DO_NOT_LEAK_NOTION',
            'UPAOI_EVIDENCE_KEY_HEX':(b'E'*32).hex(),
            'UPAOI_AUDIT_KEY_HEX':(b'A'*32).hex(),
        }
        self.github, self.notion = fixture_readers(
            self.config['UPAOI_ALLOWED_REPO'], self.config['UPAOI_ALLOWED_NOTION_PAGE'])

    def issue(self, ledger, *, now=None):
        return issue_configured_challenge(self.config, ledger, now=self.now if now is None else now)

    def sign(self, challenge, *, now=None):
        return attest_configured_preflight(self.config, challenge=challenge,
                                           github_reader=self.github, notion_reader=self.notion,
                                           now=self.now if now is None else now)

    def accept(self, ledger, signed, *, now=None, config=None):
        return verify_registered_attestation(signed, config or self.config, ledger,
                                             challenge=signed['challenge'],
                                             now=self.now if now is None else now)

    def test_first_acceptance_succeeds_and_second_rejected(self):
        with ChallengeLedger(self.path, create=True) as ledger:
            issued = self.issue(ledger)
            receipt = self.sign(issued['challenge'])
            result = self.accept(ledger, receipt)
            self.assertTrue(result['accepted'])
            self.assertTrue(result['single_use'])
            self.assertFalse(result['release_approved'])
            self.assertFalse(result['live_provider_independently_verified'])
            with self.assertRaises(EvidenceRejected):
                self.accept(ledger, receipt)

    def test_second_process_connection_rejects_replay(self):
        with ChallengeLedger(self.path, create=True) as first:
            issued = self.issue(first)
            receipt = self.sign(issued['challenge'])
            self.assertTrue(self.accept(first, receipt)['accepted'])
        with ChallengeLedger(self.path, create=False) as second:
            with self.assertRaises(EvidenceRejected):
                self.accept(second, receipt)

    def test_parallel_verifiers_accept_exactly_once(self):
        with ChallengeLedger(self.path, create=True) as ledger:
            issued = self.issue(ledger)
        receipt = self.sign(issued['challenge'])
        def worker(_):
            try:
                with ChallengeLedger(self.path) as ledger:
                    return self.accept(ledger, receipt)['accepted']
            except EvidenceRejected:
                return False
        with ThreadPoolExecutor(max_workers=8) as executor:
            answers = list(executor.map(worker, range(12)))
        self.assertEqual(answers.count(True), 1)
        self.assertEqual(answers.count(False), 11)

    def test_unissued_challenge_cannot_be_accepted(self):
        with ChallengeLedger(self.path, create=True) as ledger:
            receipt = self.sign('a'*64)
            with self.assertRaises(EvidenceRejected):
                self.accept(ledger, receipt)

    def test_failed_signature_does_not_consume_challenge(self):
        with ChallengeLedger(self.path, create=True) as ledger:
            issued = self.issue(ledger)
            receipt = self.sign(issued['challenge'])
            tampered = json.loads(json.dumps(receipt))
            tampered['receipt']['github']['identity_match'] = False
            with self.assertRaises(EvidenceRejected):
                self.accept(ledger, tampered)
            self.assertTrue(self.accept(ledger, receipt)['accepted'])

    def test_wrong_tenant_is_rejected_without_consumption(self):
        with ChallengeLedger(self.path, create=True) as ledger:
            issued = self.issue(ledger)
            receipt = self.sign(issued['challenge'])
            changed = dict(self.config, UPAOI_TENANT_ID='other-tenant')
            with self.assertRaises(EvidenceRejected):
                self.accept(ledger, receipt, config=changed)
            self.assertTrue(self.accept(ledger, receipt)['accepted'])

    def test_wrong_source_is_rejected_without_consumption(self):
        with ChallengeLedger(self.path, create=True) as ledger:
            issued = self.issue(ledger)
            receipt = self.sign(issued['challenge'])
            changed = dict(self.config, UPAOI_ALLOWED_REPO='NeuralBlitz/Other')
            with self.assertRaises(EvidenceRejected):
                self.accept(ledger, receipt, config=changed)
            self.assertTrue(self.accept(ledger, receipt)['accepted'])

    def test_expired_challenge_is_rejected(self):
        with ChallengeLedger(self.path, create=True) as ledger:
            issued = self.issue(ledger, now=self.now-301)
            receipt = self.sign(issued['challenge'])
            with self.assertRaises(EvidenceRejected):
                self.accept(ledger, receipt)

    def test_receipt_from_before_issue_is_rejected(self):
        with ChallengeLedger(self.path, create=True) as ledger:
            issued = self.issue(ledger, now=self.now)
            receipt = self.sign(issued['challenge'], now=self.now-45)
            with self.assertRaises(EvidenceRejected):
                self.accept(ledger, receipt)

    def test_key_is_never_stored_in_verifier_ledger(self):
        with ChallengeLedger(self.path, create=True) as ledger:
            issued = self.issue(ledger)
            receipt = self.sign(issued['challenge'])
            self.accept(ledger, receipt)
        raw = self.path.read_bytes()
        self.assertNotIn(self.config['UPAOI_EVIDENCE_KEY_HEX'].encode(), raw)
        self.assertNotIn(self.config['UPAOI_GITHUB_TOKEN'].encode(), raw)
        self.assertNotIn(self.config['UPAOI_NOTION_TOKEN'].encode(), raw)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_preexisting_world_readable_db_denied(self):
        self.path.touch(mode=0o644)
        self.path.chmod(0o644)
        with self.assertRaises(EvidenceRejected):
            ChallengeLedger(self.path, create=True)

    def test_symlink_database_is_denied(self):
        target = Path(self.temp.name) / 'target.sqlite'
        target.touch(mode=0o600)
        self.path.symlink_to(target)
        with self.assertRaises(EvidenceRejected):
            ChallengeLedger(self.path, create=True)

    def test_missing_database_not_created_on_verify(self):
        with self.assertRaises(EvidenceRejected):
            ChallengeLedger(self.path, create=False)
        self.assertFalse(self.path.exists())

    def test_world_writable_parent_denied(self):
        root = Path(self.temp.name) / 'unsafe'
        root.mkdir(mode=0o777)
        root.chmod(0o777)
        with self.assertRaises(EvidenceRejected):
            ChallengeLedger(root / 'store.db', create=True)

    def test_relative_database_path_denied(self):
        with self.assertRaises(EvidenceRejected):
            ChallengeLedger('verifier.sqlite', create=True)

    def test_cli_verifier_issues_and_consumes_once(self):
        env = {**os.environ, **self.config}
        for name in ('UPAOI_GITHUB_TOKEN','UPAOI_NOTION_TOKEN',
                     'UPAOI_OIDC_JWKS_JSON','UPAOI_OIDC_TEST_ACCESS_TOKEN'):
            env.pop(name, None)
        issue = subprocess.run([sys.executable, '-m', 'nb_orchestrator.cli',
                                'preflight-issue', '--challenge-db', str(self.path)],
                               env=env, capture_output=True, text=True)
        self.assertEqual(issue.returncode, 0, issue.stderr)
        registered = json.loads(issue.stdout)
        receipt = self.sign(registered['challenge'])
        evidence = Path(self.temp.name) / 'receipt.json'
        evidence.write_text(json.dumps(receipt))
        args = [sys.executable, '-m', 'nb_orchestrator.cli', 'preflight-verify-once',
                '--challenge-db', str(self.path), '--challenge', registered['challenge'],
                '--evidence-file', str(evidence)]
        first = subprocess.run(args, env=env, capture_output=True, text=True)
        second = subprocess.run(args, env=env, capture_output=True, text=True)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn('"accepted": true', first.stdout)
        self.assertNotEqual(second.returncode, 0)
        self.assertNotIn(self.config['UPAOI_EVIDENCE_KEY_HEX'], second.stderr)

    def test_cli_rejects_preflight_issue_with_fixture(self):
        env = {**os.environ, **self.config}
        result = subprocess.run([sys.executable, '-m', 'nb_orchestrator.cli',
                                 'preflight-issue', '--fixture',
                                 '--challenge-db', str(self.path)],
                                env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.path.exists())


if __name__ == '__main__':
    unittest.main()
