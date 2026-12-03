import sqlite3,unittest
from nb_orchestrator.store import Store
class StepAtomicityTests(unittest.TestCase):
    def test_event_failure_rolls_back_checkpoint(self):
        with Store() as s:
            s.start("r","w","1","d",principal_id="p")
            s.connection.execute("CREATE TRIGGER fail_event BEFORE INSERT ON events WHEN NEW.event_type='STEP_COMPLETED' BEGIN SELECT RAISE(ABORT,'synthetic failure'); END")
            with self.assertRaises(sqlite3.IntegrityError):
                s.store_step("r","s",{"ok":True},verification="schema")
            self.assertEqual(s.outputs("r"),{})
            self.assertEqual([e["type"] for e in s.events("r")],["RECEIVED"])
