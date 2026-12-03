import unittest
from nb_orchestrator.m4_db_error import classify_sqlstate,Failure
class DbErrorTests(unittest.TestCase):
    def test_commit_connection_loss_unknown(self):
        for state in (None,"08006"):
            self.assertEqual(classify_sqlstate(state,commit_attempted=True),Failure.UNKNOWN_COMMIT)
            self.assertEqual(classify_sqlstate(state),Failure.HOLD)
    def test_conflict_and_denial(self):
        self.assertEqual(classify_sqlstate("40001"),Failure.CONTENTION)
        self.assertEqual(classify_sqlstate("42501"),Failure.DENIED)
        self.assertEqual(classify_sqlstate("23505"),Failure.INVALID_REQUEST)
