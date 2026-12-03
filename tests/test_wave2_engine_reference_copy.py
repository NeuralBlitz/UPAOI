import unittest
from nb_orchestrator.engine import Engine
class ReferenceIsolationTests(unittest.TestCase):
    def test_nested_dependency_is_detached(self):
        outputs={"a":{"nested":{"v":[1]}}}
        result=Engine._resolve({"$ref":"a.nested"},outputs,("a",))
        result["v"].append(2)
        self.assertEqual(outputs["a"]["nested"]["v"],[1])
