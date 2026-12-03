import unittest
from nb_orchestrator.engine import Engine
from nb_orchestrator.models import Step, Workflow

class IterativeDagTests(unittest.TestCase):
    def test_deep_reverse_ordered_chain(self):
        steps = tuple(Step(f"s{i}", "local.read", "1", "a", {}, (f"s{i-1}",) if i else ())
                      for i in reversed(range(1500)))
        self.assertEqual([s.step_id for s in Engine.ordered(Workflow("chain", "1", steps))],
                         [f"s{i}" for i in range(1500)])
    def test_duplicate_dependency_rejected(self):
        steps = (Step("a", "x", "1", "a"), Step("b", "x", "1", "a", {}, ("a", "a")))
        with self.assertRaises(ValueError):
            Engine.ordered(Workflow("duplicate", "1", steps))
