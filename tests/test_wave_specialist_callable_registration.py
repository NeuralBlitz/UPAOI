import unittest
from nb_orchestrator.agent_runtime import SpecialistContract, SpecialistRuntime

class SpecialistRegistrationTests(unittest.TestCase):
    def test_invalid_callback_does_not_reserve_identity(self):
        runtime = SpecialistRuntime()
        contract = SpecialistContract("worker", "1", {}, {}, frozenset())
        for handler, reviewer in ((None, lambda p, o: True), (lambda p: {}, None)):
            with self.assertRaises(ValueError):
                runtime.register(contract, handler, reviewer_id="reviewer", reviewer=reviewer)
        runtime.register(contract, lambda p: {}, reviewer_id="reviewer", reviewer=lambda p, o: True)
