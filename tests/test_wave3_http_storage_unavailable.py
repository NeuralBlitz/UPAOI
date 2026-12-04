import sqlite3,unittest
from unittest.mock import Mock
from fastapi.testclient import TestClient
from nb_orchestrator.enterprise_http import create_app
class StorageUnavailableTests(unittest.TestCase):
    def test_sqlite_failure_is_sanitized(self):
        gateway=Mock()
        gateway.execute.side_effect=sqlite3.OperationalError("private storage details")
        with TestClient(create_app(gateway)) as c:
            r=c.post("/v1/runs",headers={"authorization":"Bearer test"},json={"workflow_key":"read","request_id":"r"})
        self.assertEqual(r.status_code,503)
        self.assertEqual(r.json(),{"detail":"service storage unavailable"})
        self.assertEqual(r.headers["Cache-Control"],"no-store")
