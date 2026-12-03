import unittest
from nb_orchestrator.m4_projection import JournalRecord, ProjectionRejected, replay

class ProjectionTests(unittest.TestCase):
    def event(self, seq, kind, tenant="a"):
        return JournalRecord(tenant, "r", seq, kind)
    def test_replay_is_deterministic(self):
        records = [self.event(1,"RECEIVED"), self.event(2,"RUNNING"),
                   self.event(3,"FAILED"), self.event(4,"RUNNING"), self.event(5,"COMPLETED")]
        result = replay(records, tenant_id="a", run_id="r")
        self.assertEqual(result, replay(iter(records), tenant_id="a", run_id="r"))
        self.assertEqual((result.last_seq,result.status),(5,"COMPLETED"))
    def test_gap_foreign_stream_and_illegal_transition(self):
        first = self.event(1,"RECEIVED")
        for records in ([], [first,self.event(3,"RUNNING")],
                        [first,self.event(2,"RUNNING","b")],
                        [first,self.event(2,"COMPLETED")]):
            with self.assertRaises(ProjectionRejected):
                replay(records,tenant_id="a",run_id="r")
