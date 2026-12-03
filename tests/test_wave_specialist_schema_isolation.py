import unittest
from nb_orchestrator.agent_runtime import DispatchDenied, SpecialistContract, SpecialistRuntime

class SpecialistIsolationTests(unittest.TestCase):
    def test_contract_schema_is_detached(self):
        schema = {"type": "object"}
        runtime = SpecialistRuntime()
        runtime.register(SpecialistContract("a", "1", schema, {}, frozenset()), lambda p: {},
                         reviewer_id="b", reviewer=lambda *_: True)
        schema.clear()
        self.assertEqual(runtime._contracts["a"].input_schema, {"type": "object"})
    def test_invalid_unicode_is_denied(self):
        with self.assertRaises(DispatchDenied):
            SpecialistRuntime._clone_json({"v": "\ud800"}, limit=100)
