import unittest
from unittest.mock import Mock
from fastapi.testclient import TestClient
from nb_orchestrator.enterprise_http import create_app
class BearerBoundaryTests(unittest.TestCase):
    def test_blank_and_whitespace_tokens_never_dispatch(self):
        g=Mock()
        with TestClient(create_app(g)) as c:
            for token in ("Bearer ","Bearer a b","Bearer  a"):
                r=c.post("/v1/runs",headers={"authorization":token},json={"workflow_key":"a","request_id":"b"})
                self.assertEqual(r.status_code,401)
        g.execute.assert_not_called()
