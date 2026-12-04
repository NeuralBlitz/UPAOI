"""Strict HTTP parsing and synchronized SQLite readiness regression tests.

No actual identity provider or external provider is contacted in these cases.
"""
from __future__ import annotations

import sqlite3
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

from fastapi.testclient import TestClient

from nb_orchestrator.enterprise_gateway import EnterpriseGateway
from nb_orchestrator.enterprise_http import create_app
from nb_orchestrator.enterprise_quota import AdmissionQuotaUnavailable
from nb_orchestrator.store import Store


class HttpAdmissionHardeningTests(unittest.TestCase):
    def setUp(self):
        self.gateway = Mock(spec=["check_ready", "execute"])
        self.gateway.execute.return_value = {
            "request_id": "stable-1", "status": "COMPLETED", "outputs": {}, "reason": None,
        }
        self.client_context = TestClient(create_app(self.gateway))
        self.client = self.client_context.__enter__()
        self.addCleanup(self.client_context.__exit__, None, None, None)
        self.headers = {"authorization": "Bearer TEST_ONLY", "content-type": "application/json"}
        self.body = b'{"workflow_key":"source-inventory","request_id":"stable-1"}'

    def test_canonical_json_request_is_admitted(self):
        response = self.client.post("/v1/runs", content=self.body, headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.gateway.execute.assert_called_once_with(
            token="TEST_ONLY", workflow_key="source-inventory", client_request_id="stable-1",
        )

    def test_quota_clock_failure_returns_sanitized_503(self):
        self.gateway.execute.side_effect = AdmissionQuotaUnavailable("internal details")
        response = self.client.post("/v1/runs", content=self.body, headers=self.headers)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "service admission unavailable"})

    def test_duplicate_request_id_is_rejected_before_dispatch(self):
        raw = (b'{"workflow_key":"source-inventory","request_id":"good",'
               b'"request_id":"hidden"}')
        response = self.client.post("/v1/runs", content=raw, headers=self.headers)
        self.assertEqual(response.status_code, 400, response.text)
        self.gateway.execute.assert_not_called()

    def test_duplicate_workflow_is_rejected_before_dispatch(self):
        raw = (b'{"workflow_key":"permitted","workflow_key":"another",'
               b'"request_id":"stable-1"}')
        response = self.client.post("/v1/runs", content=raw, headers=self.headers)
        self.assertEqual(response.status_code, 400, response.text)
        self.gateway.execute.assert_not_called()

    def test_duplicate_content_type_headers_are_rejected(self):
        headers = [("authorization", "Bearer TEST_ONLY"),
                   ("content-type", "application/json"),
                   ("content-type", "application/json")]
        response = self.client.post("/v1/runs", content=self.body, headers=headers)
        self.assertEqual(response.status_code, 400, response.text)
        self.gateway.execute.assert_not_called()

    def test_missing_json_content_type_is_rejected(self):
        response = self.client.post("/v1/runs", content=self.body,
                                    headers={"authorization": "Bearer TEST_ONLY",
                                             "content-type": "text/plain"})
        self.assertEqual(response.status_code, 400)
        self.gateway.execute.assert_not_called()

    def test_oversize_body_still_rejects_before_dispatch(self):
        response = self.client.post("/v1/runs", content=b"x" * 4097, headers=self.headers)
        self.assertEqual(response.status_code, 413)
        self.gateway.execute.assert_not_called()


class ReadinessSynchronizationTests(unittest.TestCase):
    def test_store_ping_blocks_until_worker_lock_released(self):
        with Store(":memory:") as store:
            began = threading.Event()
            completed = threading.Event()
            def worker():
                began.set()
                store.ping()
                completed.set()
            with ThreadPoolExecutor(max_workers=1) as pool:
                with store._lock:
                    future = pool.submit(worker)
                    self.assertTrue(began.wait(timeout=2))
                    self.assertFalse(completed.wait(timeout=0.08),
                                     "readiness must not use SQLite concurrently with writes")
                future.result(timeout=2)
                self.assertTrue(completed.is_set())

    def test_closed_store_fails_readiness(self):
        store = Store(":memory:")
        store.close()
        with self.assertRaises(sqlite3.ProgrammingError):
            store.ping()

    def test_gateway_calls_synchronized_store_ping(self):
        gateway = object.__new__(EnterpriseGateway)
        gateway.audit = Mock()
        gateway.audit_anchor_reader = None
        gateway.verifier = Mock(spec=[])
        gateway.engine = Mock()
        gateway.engine.store = Mock(spec=["ping"])
        gateway.quota = Mock(spec=["ping"])
        gateway.check_ready()
        gateway.engine.store.ping.assert_called_once_with()
        gateway.quota.ping.assert_called_once_with()
        gateway.audit.verify.assert_called_once_with()

    def test_http_readiness_maps_unusable_store_to_503(self):
        fake = Mock(spec=["check_ready", "execute"])
        fake.check_ready.side_effect = sqlite3.ProgrammingError("closed connection")
        with TestClient(create_app(fake)) as client:
            response = client.get("/health/ready")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "service not ready"})


if __name__ == "__main__":
    unittest.main()
