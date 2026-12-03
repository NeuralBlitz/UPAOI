import unittest
from nb_orchestrator.models import Workflow,Step
from nb_orchestrator.workflow_inspection import inspect_workflow
class WorkflowInspectionTests(unittest.TestCase):
    def test_fork_join_critical_path(self):
        w=Workflow("w","1",(Step("d","local.read","1","a",{},("b","c")),Step("c","local.read","1","a",{},("a",)),Step("b","local.read","1","a",{},("a",)),Step("a","local.read","1","a")))
        r=inspect_workflow(w)
        self.assertEqual((r["steps"],r["edges"],r["critical_path_steps"]),(4,4,3))
        self.assertFalse(r["dispatch_performed"])
