import tempfile,unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from nb_orchestrator.enterprise_audit import AuditJournal
class ConcurrentAuditTests(unittest.TestCase):
    def test_concurrent_connections_append_contiguous_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"audit.db"
            key=b"test-key"*4
            initial=AuditJournal(path,signing_key=key)
            initial.close()
            def append(i):
                journal=AuditJournal(path,signing_key=key)
                try:
                    return journal.append("RUN_ADMITTED",f"{i:064x}",{"workflow_key":"read"})
                finally:
                    journal.close()
            with ThreadPoolExecutor(max_workers=6) as p:
                seq=list(p.map(append,range(24)))
            self.assertEqual(sorted(seq),list(range(1,25)))
            j=AuditJournal(path,signing_key=key)
            try:
                self.assertEqual(j.verify()["count"],24)
            finally:
                j.close()
