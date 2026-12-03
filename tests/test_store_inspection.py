import sqlite3
import tempfile
import unittest
from pathlib import Path
from nb_orchestrator.store import Store
from nb_orchestrator.store_inspection import inspect_execution_store, StoreInspectionFailed

class StoreInspectionTests(unittest.TestCase):
    def test_read_only_aggregate_report_and_missing_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "execution.db"
            with Store(path) as store:
                store.start("r", "w", "1", "digest", principal_id="private-principal")
                store.claim("r", principal_id="private-principal", token="private-token")
            report = inspect_execution_store(path)
            self.assertEqual(report["counts"]["executions"],1)
            self.assertEqual(report["claimed_runs"],1)
            self.assertFalse(report["restore_verified"])
            self.assertNotIn("private", str(report))
            with self.assertRaises(StoreInspectionFailed):
                inspect_execution_store(Path(tmp)/"missing.db")
            self.assertFalse((Path(tmp)/"missing.db").exists())
    def test_foreign_key_damage_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"bad.db"
            with Store(path):
                pass
            with sqlite3.connect(path) as conn:
                conn.execute("INSERT INTO step_results VALUES ('missing','step','{}','now')")
            with self.assertRaises(StoreInspectionFailed):
                inspect_execution_store(path)
