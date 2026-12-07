import tempfile,unittest
from pathlib import Path
from nb_orchestrator.store import Store
from nb_orchestrator.store_semantic_check import check_checkpoint_events
class SemanticCheckTests(unittest.TestCase):
    def test_detect_missing_completion_and_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"store.db"
            with Store(p) as s:
                s.start("r","w","1","d",principal_id="p")
                s.store_step("r","s",{"ok":True},verification="schema")
                self.assertTrue(check_checkpoint_events(p)["consistent"])
                s.emit("r","STEP_COMPLETED","s")
                self.assertEqual(check_checkpoint_events(p)["duplicate_completion"],1)
                with s.connection:
                    s.connection.execute("DELETE FROM events WHERE event_type='STEP_COMPLETED'")
                self.assertEqual(check_checkpoint_events(p)["missing_completion"],1)
