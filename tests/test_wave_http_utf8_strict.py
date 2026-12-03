import unittest
from unittest.mock import Mock
from fastapi.testclient import TestClient
from nb_orchestrator.enterprise_http import create_app

class HttpUtf8Tests(unittest.TestCase):
    def test_utf16_and_deep_json_rejected_without_dispatch(self):
        gateway = Mock()
        headers = {"content-type": "application/json", "authorization": "Bearer test"}
        with TestClient(create_app(gateway)) as client:
            for raw in ('{"workflow_key":"a","request_id":"b"}'.encode("utf-16"),
                        b'['*1500 + b']'*1500):
                response = client.post("/v1/runs", content=raw, headers=headers)
                self.assertEqual(response.status_code, 400)
        gateway.execute.assert_not_called()
