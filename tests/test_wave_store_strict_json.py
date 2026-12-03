import unittest
from nb_orchestrator.store import Store

class StrictStoreTests(unittest.TestCase):
    def test_nonfinite_output_and_event_rollback(self):
        with Store() as store:
            store.start("r", "w", "1", "d", principal_id="p")
            for value in (float("nan"), float("inf"), -float("inf")):
                with self.assertRaises(ValueError):
                    store.store_step("r", "s", {"v":value}, verification="schema")
                with self.assertRaises(ValueError):
                    store.emit("r", "TEST", detail={"v":value})
            self.assertEqual(store.outputs("r"), {})
            self.assertEqual(len(store.events("r")), 1)
