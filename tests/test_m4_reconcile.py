import unittest
from nb_orchestrator.m4_reconcile import classify,Recovery
class RecoveryTests(unittest.TestCase):
    def test_unknown_never_resumes(self):
        for risk in ("P0","P1","P2","P3"):
            self.assertEqual(classify(risk=risk,state="UNKNOWN"),Recovery.QUARANTINE)
    def test_receipt_is_required(self):
        self.assertEqual(classify(risk="P0",state="VERIFIED"),Recovery.HOLD)
        self.assertEqual(classify(risk="P0",state="VERIFIED",receipt_verified=True),Recovery.COMPLETE)
