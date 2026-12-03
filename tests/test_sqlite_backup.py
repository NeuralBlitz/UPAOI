import tempfile,unittest,sqlite3
from pathlib import Path
from nb_orchestrator.store import Store
from nb_orchestrator.sqlite_backup import backup_database
class BackupTests(unittest.TestCase):
    def test_new_backup_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"source.db"; d=Path(tmp)/"copy.db"
            with Store(p) as s:
                s.start("r","w","1","d",principal_id="p")
                report=backup_database(p,d)
                self.assertFalse(report["restore_verified"])
                with sqlite3.connect(d) as copy:
                    self.assertEqual(copy.execute("SELECT count(*) FROM executions").fetchone()[0],1)
                with self.assertRaises(FileExistsError):
                    backup_database(p,d)
