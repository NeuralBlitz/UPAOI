import unittest
from concurrent.futures import ThreadPoolExecutor
from nb_orchestrator.m4_budget import WorkBudget
class WorkBudgetTests(unittest.TestCase):
    def test_contention_cannot_overspend(self):
        b=WorkBudget(10)
        with ThreadPoolExecutor(max_workers=12) as pool:
            self.assertEqual(sum(pool.map(b.reserve,[1]*40)),10)
        self.assertEqual(b.snapshot().remaining,0)
    def test_invalid_reservation_does_not_charge(self):
        b=WorkBudget(5)
        with self.assertRaises(ValueError):
            b.reserve(True)
        self.assertEqual(b.snapshot().remaining,5)
