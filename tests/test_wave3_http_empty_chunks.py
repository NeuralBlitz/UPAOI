import unittest
from unittest.mock import Mock
from fastapi.testclient import TestClient
from nb_orchestrator.enterprise_http import create_app
class StreamingTests(unittest.TestCase):
    def test_fragmented_body_and_overflow(self):
        g=Mock()
        g.execute.return_value={"status":"COMPLETED"}
        with TestClient(create_app(g,max_body_bytes=256)) as c:
            headers={"content-type":"application/json","authorization":"Bearer test"}
            r=c.post("/v1/runs",headers=headers,content=iter([b"",b'{"workflow_key":"x",',b"",b'"request_id":"y"}']))
            self.assertEqual(r.status_code,200)
            r=c.post("/v1/runs",headers=headers,content=iter([b"x"*200,b"y"*100]))
            self.assertEqual(r.status_code,413)
        g.execute.assert_called_once()
