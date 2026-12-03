import unittest
from nb_orchestrator.m4_event_batch import validate_batch
class EventBatchTests(unittest.TestCase):
    def test_page_sequence_and_stream(self):
        row=dict(tenant_id="t",run_id="r",seq=2,payload={})
        self.assertEqual(validate_batch([row],tenant="t",run="r",after=1).last_seq,2)
        for bad in ({**row,"seq":3},{**row,"tenant_id":"u"},{**row,"payload":[]},row):
            after=2 if bad is row else 1
            with self.assertRaises(ValueError):
                validate_batch([bad],tenant="t",run="r",after=after)
