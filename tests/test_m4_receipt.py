import unittest
from nb_orchestrator.m4_receipt import receipt_digest
class ReceiptTests(unittest.TestCase):
    def test_strict_metadata(self):
        r=dict(provider="github",operation="read",request_id="opaque",payload_digest="a"*64,observed_at=100)
        self.assertEqual(receipt_digest(r),receipt_digest(dict(reversed(list(r.items())))))
        for bad in ({**r,"token":"secret"},{**r,"observed_at":True},{**r,"payload_digest":"bad"}):
            with self.assertRaises(ValueError):
                receipt_digest(bad)
