import tempfile,unittest
from pathlib import Path
from nb_orchestrator.enterprise_quota import QuotaLedger
from nb_orchestrator.quota_inspection import inspect_quota
class QuotaInspectionTests(unittest.TestCase):
    def test_detect_counter_ahead_of_floor(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"quota.db"
            q=QuotaLedger(p,clock=lambda:120)
            try:
                q.reserve(tenant_digest="a"*64,principal_digest="b"*64)
                self.assertTrue(inspect_quota(p)["consistent"])
                q.connection.execute("UPDATE admission_clock SET highest_bucket=0")
                self.assertFalse(inspect_quota(p)["consistent"])
            finally:
                q.close()
