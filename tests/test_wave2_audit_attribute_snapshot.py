import unittest
from nb_orchestrator.enterprise_audit import AuditJournal
class MutatingJournal(AuditJournal):
    def _encode(self,obj):
        raw=super()._encode(obj)
        if "workflow_key" in obj and "seq" not in obj:
            obj["workflow_key"]="changed"
        return raw
class AuditSnapshotTests(unittest.TestCase):
    def test_mac_uses_persisted_snapshot(self):
        journal=MutatingJournal(":memory:",signing_key=b"k"*32)
        try:
            journal.append("RUN_ADMITTED","a"*64,{"workflow_key":"original"})
            self.assertEqual(journal.verify()["count"],1)
            self.assertIn("original",journal.connection.execute("SELECT attributes FROM gateway_audit").fetchone()[0])
        finally:
            journal.close()
