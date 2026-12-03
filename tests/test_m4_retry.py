import unittest
from nb_orchestrator.m4_retry import decide_retry

class RetryPolicyTests(unittest.TestCase):
    def test_read_only_backoff_is_bounded(self):
        kwargs = dict(risk="P0", outcome="TRANSIENT_READ_FAILURE", remaining_ms=5000)
        self.assertEqual(decide_retry(attempts=1, **kwargs).delay_ms,250)
        self.assertEqual(decide_retry(attempts=2, **kwargs).delay_ms,500)
        self.assertFalse(decide_retry(attempts=3, **kwargs).retry)
    def test_unknown_or_consequential_outcome_never_retried(self):
        for risk, outcome in (("P0","UNKNOWN"),("P1","TRANSIENT_READ_FAILURE"),("P0","DENIED")):
            self.assertFalse(decide_retry(risk=risk,outcome=outcome,attempts=1,remaining_ms=5000).retry)
    def test_deadline_and_invalid_budget(self):
        args = dict(risk="P0",outcome="TRANSIENT_READ_FAILURE",attempts=1)
        self.assertFalse(decide_retry(**args,remaining_ms=250).retry)
        with self.assertRaises(ValueError):
            decide_retry(**args,remaining_ms=True)
