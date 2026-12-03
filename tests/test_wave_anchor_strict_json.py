import tempfile
import unittest
from pathlib import Path
from nb_orchestrator.enterprise_anchor import ExternalAnchorFile
from nb_orchestrator.enterprise_audit import AuditIntegrityError

class StrictCheckpointTests(unittest.TestCase):
    def test_ambiguous_and_nonfinite_checkpoints_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "anchor.json"
            for content in ('{"count":1,"count":2}', '{"count":NaN}'):
                path.write_text(content)
                with self.assertRaises(AuditIntegrityError):
                    ExternalAnchorFile(path)()
