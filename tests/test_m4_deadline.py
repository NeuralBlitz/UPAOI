import unittest
from nb_orchestrator.m4_deadline import Deadline
class DeadlineTests(unittest.TestCase):
    def test_budget_and_reserve(self):
        now=[1000000]
        d=Deadline.start(1000,clock=lambda:now[0])
        self.assertEqual(d.allocate(cap_ms=800,reserve_ms=300),700)
        now[0]+=900000000
        self.assertEqual(d.allocate(cap_ms=800,reserve_ms=100),0)
        now[0]+=200000000
        self.assertEqual(d.remaining_ms(),0)
    def test_bad_budget(self):
        with self.assertRaises(ValueError):
            Deadline.start(True)
