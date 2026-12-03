import unittest
from nb_orchestrator.enterprise_quota import QuotaLedger

class QuotaConfigTests(unittest.TestCase):
    def test_noninteger_budget_rejected(self):
        for kwargs in ({"principal_limit": True}, {"tenant_limit": 100.5}, {"window_seconds": 60.5}, {"window_seconds": True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                QuotaLedger(":memory:", **kwargs)
    def test_integer_budget_accepted(self):
        ledger = QuotaLedger(":memory:", tenant_limit=2, principal_limit=1, window_seconds=10)
        ledger.close()
