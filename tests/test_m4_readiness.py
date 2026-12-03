import unittest
from nb_orchestrator.m4_readiness import aggregate
class ReadinessTests(unittest.TestCase):
    def test_every_dependency_required(self):
        probes=dict(identity=True,journal=True,lease=True,effects=True,audit=True)
        self.assertTrue(aggregate(probes).ready)
        probes["lease"]=False
        self.assertEqual(aggregate(probes).unavailable,("lease",))
        probes.pop("audit")
        with self.assertRaises(ValueError):
            aggregate(probes)
