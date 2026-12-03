import unittest
from unittest.mock import Mock
from nb_orchestrator.engine import Engine
from nb_orchestrator.models import Step,Workflow
class StrictWorkflowIdentityTests(unittest.TestCase):
    def test_nonfinite_spec_is_rejected_before_store_start(self):
        store=Mock()
        engine=Engine(Mock(),store,{}, {})
        workflow=Workflow("w","1",(Step("s","local.read","1","a",{"v":float("nan")}),))
        with self.assertRaises(ValueError):
            engine.run(workflow,request_id="r",principal_id="p",requested_grants=set())
        store.start.assert_not_called()
