import sqlite3,tempfile,unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from nb_orchestrator.store import Store
class ConcurrentLegacyMigrationTests(unittest.TestCase):
    def test_two_workers_upgrade_legacy_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"legacy.db"
            with sqlite3.connect(p) as db:
                db.execute("CREATE TABLE executions(request_id TEXT PRIMARY KEY,workflow_id TEXT NOT NULL,workflow_version TEXT NOT NULL,spec_digest TEXT NOT NULL,status TEXT NOT NULL,reason TEXT,updated_at TEXT NOT NULL)")
            def open_store(_):
                with Store(p) as s:
                    return {r[1] for r in s.connection.execute("PRAGMA table_info(executions)")}
            with ThreadPoolExecutor(max_workers=2) as pool:
                for columns in pool.map(open_store,range(2)):
                    self.assertTrue({"principal_id","claim_token"}<=columns)
