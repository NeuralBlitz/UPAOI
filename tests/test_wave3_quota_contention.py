import tempfile,unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from nb_orchestrator.enterprise_quota import QuotaLedger,AdmissionQuotaExceeded
class QuotaContentionTests(unittest.TestCase):
    def test_two_connections_share_atomic_tenant_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"quota.db"
            def attempt(i):
                q=QuotaLedger(path,tenant_limit=5,principal_limit=5,clock=lambda:120)
                try:
                    q.reserve(tenant_digest="a"*64,principal_digest=f"{i:064x}")
                    return True
                except AdmissionQuotaExceeded:
                    return False
                finally:
                    q.close()
            with ThreadPoolExecutor(max_workers=8) as p:
                self.assertEqual(sum(p.map(attempt,range(24))),5)
            q=QuotaLedger(path,tenant_limit=5,principal_limit=5,clock=lambda:120)
            try:
                self.assertEqual(q.connection.execute("SELECT used FROM admission_quota WHERE dimension='tenant'").fetchone()[0],5)
                self.assertEqual(q.connection.execute("SELECT count(*) FROM admission_quota WHERE dimension='principal'").fetchone()[0],5)
            finally:
                q.close()
