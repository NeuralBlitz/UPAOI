import tempfile
import unittest
from pathlib import Path
from nb_orchestrator.enterprise_anchor import ExternalAnchorFile
from nb_orchestrator.enterprise_audit import AuditIntegrityError
class AnchorDepthTests(unittest.TestCase):
    def test_deep_checkpoint_is_sanitized(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"anchor.json"
            path.write_text("["*1500+"]"*1500)
            with self.assertRaises(AuditIntegrityError):
                ExternalAnchorFile(path)()
