import json
import tempfile
import unittest
from pathlib import Path
from nb_orchestrator.health import HealthSnapshot

class HealthSummaryTests(unittest.TestCase):
    def test_inconsistent_and_malformed_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "health.json"
            summary = dict(exposed=1, tested=1, response_ok=1, blocked=0, not_tested=0)
            good = dict(plugin="test", status="response_ok", details="ok")
            for row, counts in [(good, {**summary, "tested": 0}), (None, summary),
                                ({**good, "status": []}, summary)]:
                path.write_text(json.dumps(dict(items=[row], summary=counts)))
                with self.assertRaises(ValueError):
                    HealthSnapshot.from_file(path)
            path.write_text(json.dumps(dict(items=[good], summary=summary)))
            self.assertEqual(HealthSnapshot.from_file(path).counts()["response_ok"], 1)
