import unittest
from nb_orchestrator.enterprise_quota import QuotaLedger,AdmissionQuotaUnavailable
class ClockSourceTests(unittest.TestCase):
    def test_failed_clock_does_not_charge(self):
        def bad():
            raise RuntimeError("private clock failure")
        q=QuotaLedger(":memory:",clock=bad)
        try:
            with self.assertRaisesRegex(AdmissionQuotaUnavailable,"^admission clock unavailable$"):
                q.reserve(tenant_digest="a"*64,principal_digest="b"*64)
            self.assertEqual(q.connection.execute("SELECT count(*) FROM admission_quota").fetchone()[0],0)
        finally:
            q.close()
