import unittest
from nb_orchestrator.m4_effect_identity import effect_identity

class EffectIdentityTests(unittest.TestCase):
    def test_order_and_payload_binding(self):
        args=dict(tenant="t",run="r",step="s",operation="read")
        a=effect_identity(**args,arguments={"b":2,"a":1})
        self.assertEqual(a,effect_identity(**args,arguments={"a":1,"b":2}))
        b=effect_identity(**args,arguments={"a":2})
        self.assertEqual(a["effect_key"],b["effect_key"])
        self.assertNotEqual(a["payload_digest"],b["payload_digest"])
        self.assertNotEqual(a["effect_key"],effect_identity(**{**args,"tenant":"u"},arguments={})["effect_key"])
    def test_nonfinite_and_empty_identity(self):
        with self.assertRaises(ValueError):
            effect_identity(tenant="t",run="r",step="s",operation="read",arguments={"x":float("nan")})
        with self.assertRaises(ValueError):
            effect_identity(tenant="",run="r",step="s",operation="read",arguments={})
