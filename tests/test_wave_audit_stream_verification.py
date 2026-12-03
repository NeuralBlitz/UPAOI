import unittest
from nb_orchestrator.enterprise_audit import AuditJournal, AuditIntegrityError

class AuditStreamTests(unittest.TestCase):
    def test_empty_and_populated_chain_counts(self):
        journal = AuditJournal(":memory:", signing_key=b"k"*32)
        try:
            self.assertEqual(journal.verify()["count"], 0)
            for _ in range(30):
                journal.append("RUN_ADMITTED", "a"*64, {"workflow_key":"read"})
            self.assertEqual(journal.verify()["count"], 30)
            journal.connection.execute("DELETE FROM gateway_audit WHERE seq=15")
            with self.assertRaises(AuditIntegrityError):
                journal.verify()
        finally:
            journal.close()
