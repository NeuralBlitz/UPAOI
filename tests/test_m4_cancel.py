import unittest
from concurrent.futures import ThreadPoolExecutor
from nb_orchestrator.m4_cancel import Cancellation
class CancellationTests(unittest.TestCase):
    def test_first_reason_wins_under_contention(self):
        c=Cancellation()
        self.assertTrue(c.may_start())
        with ThreadPoolExecutor(max_workers=8) as pool:
            wins=list(pool.map(c.request,["operator","deadline"]*8))
        self.assertEqual(sum(wins),1)
        self.assertFalse(c.may_start())
        self.assertIn(c.snapshot().reason,{"operator","deadline"})
    def test_unknown_reason(self):
        c=Cancellation()
        with self.assertRaises(ValueError):
            c.request("secret")
        self.assertFalse(c.snapshot().requested)
