import unittest
from nb_orchestrator.enterprise_audit import AuditJournal
class AuditScalarTests(unittest.TestCase):
    def test_non_scalar_and_control_fields_denied(self):
        j=AuditJournal(":memory:",signing_key=b"k"*32)
        try:
            for value in ({"token":"secret"},["bad"],True,"a\n", "x"*129):
                with self.assertRaises(ValueError):
                    j.append("RUN_ADMITTED","a"*64,{"workflow_key":value})
            self.assertEqual(j.verify()["count"],0)
        finally:
            j.close()
