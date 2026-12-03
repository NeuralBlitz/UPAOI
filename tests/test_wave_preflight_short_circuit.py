import unittest
from unittest.mock import Mock
from nb_orchestrator.pilot_preflight import PreflightFailed, verify_source_reads

class PreflightShortCircuitTests(unittest.TestCase):
    def test_bad_first_source_does_not_contact_second(self):
        notion = Mock()
        with self.assertRaises(PreflightFailed):
            verify_source_reads(repo="NeuralBlitz/UPAOI", page_id="41325ca4-47c1-81ac-82ae-e167d8fe80fd",
                                github_reader=lambda _: {"provider":"github","full_name":"wrong/repo"},
                                notion_reader=notion)
        notion.assert_not_called()
