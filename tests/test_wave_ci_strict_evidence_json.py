import unittest
from unittest.mock import MagicMock, patch
from nb_orchestrator.ci_gate import CiEvidenceUnavailable, github_json

class CiStrictJsonTests(unittest.TestCase):
    def test_ambiguous_and_deep_evidence_fail_closed(self):
        response = MagicMock()
        response.status = 200
        response.__enter__.return_value = response
        opener = MagicMock()
        opener.open.return_value = response
        with patch("nb_orchestrator.ci_gate.build_opener", return_value=opener):
            for raw in (b'{"status":"failed","status":"success"}', b'{"x":NaN}', b'['*1500+b']'*1500):
                response.read.return_value = raw
                with self.assertRaises(CiEvidenceUnavailable):
                    github_json("/repos/NeuralBlitz/UPAOI/pulls/26")
