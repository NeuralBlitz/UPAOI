import unittest
from nb_orchestrator.agent_runtime import SpecialistRuntime,DispatchDenied
class SpecialistDepthTests(unittest.TestCase):
    def test_excessive_nesting_rejected(self):
        v={}
        for _ in range(1600):
            v={"x":v}
        with self.assertRaises(DispatchDenied):
            SpecialistRuntime._clone_json(v,limit=65536)
