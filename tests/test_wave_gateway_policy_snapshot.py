import unittest
from unittest.mock import Mock
from nb_orchestrator.enterprise_gateway import EnterpriseGateway, TenantPolicy
from nb_orchestrator.models import Workflow, Step

class GatewayPolicySnapshotTests(unittest.TestCase):
    def test_caller_cannot_change_registered_workflow_arguments(self):
        step = Step("a", "local.read", "1", "worker", {"value": "original"})
        flow = Workflow("flow", "1", (step,))
        catalog = {"read": flow}
        tenants = {"tenant": TenantPolicy(frozenset({"read"}), frozenset({"local.read"}), frozenset())}
        engine = Mock()
        engine.ordered.return_value = [step]
        engine.registry.get.return_value.risk = "P0"
        gateway = EnterpriseGateway(engine=engine, verifier=Mock(), audit=Mock(),
                                    catalog=catalog, tenants=tenants)
        step.arguments["value"] = "changed"
        catalog.clear()
        tenants.clear()
        self.assertEqual(gateway.catalog["read"].steps[0].arguments["value"], "original")
        self.assertIn("tenant", gateway.tenants)
