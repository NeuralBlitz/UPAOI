import unittest
from nb_orchestrator.agent_runtime import SpecialistContract
class SpecialistContractBounds(unittest.TestCase):
    def test_bad_bounds(self):
        for size in (True,1.5,float("nan"),1048577,0):
            with self.assertRaises(ValueError):
                SpecialistContract("a","1",{}, {},frozenset(),max_payload_bytes=size)
