import unittest
from nb_orchestrator.enterprise_audit import AuditJournal,AuditIntegrityError
class AuditPrefixTests(unittest.TestCase):
    def test_old_anchor_accepts_extension_not_modified_prefix(self):
        j=AuditJournal(":memory:",signing_key=b"k"*32)
        try:
            j.append("RUN_ADMITTED","a"*64,{"workflow_key":"read"})
            anchor=j.issue_anchor()
            j.append("RUN_COMPLETED","a"*64,{"status":"COMPLETED"})
            self.assertEqual(j.verify_anchor(anchor)["anchored_count"],1)
            j.connection.execute("DELETE FROM gateway_audit WHERE seq=1")
            with self.assertRaises(AuditIntegrityError):
                j.verify_anchor(anchor)
        finally:
            j.close()
