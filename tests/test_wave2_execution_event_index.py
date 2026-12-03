import unittest
from nb_orchestrator.store import Store
class ExecutionIndexTests(unittest.TestCase):
    def test_run_event_index_exists_and_preserves_order(self):
        with Store() as store:
            store.start("r","w","1","d",principal_id="p")
            store.emit("r","TEST")
            indexes=store.connection.execute("PRAGMA index_list(events)").fetchall()
            self.assertIn("events_request_seq",{row[1] for row in indexes})
            plan=store.connection.execute("EXPLAIN QUERY PLAN SELECT * FROM events WHERE request_id=? ORDER BY seq",("r",)).fetchall()
            self.assertTrue(any("events_request_seq" in row[-1] for row in plan))
            self.assertEqual([e["type"] for e in store.events("r")],["RECEIVED","TEST"])
