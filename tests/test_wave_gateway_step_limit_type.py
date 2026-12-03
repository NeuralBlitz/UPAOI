import unittest
from unittest.mock import Mock
from nb_orchestrator.enterprise_gateway import EnterpriseGateway

class GatewayLimitTests(unittest.TestCase):
    def test_noninteger_step_budget_rejected_before_audit(self):
        for limit in (True, 1.5, "16"):
            with self.subTest(limit=limit):
                audit = Mock()
                with self.assertRaises(ValueError):
                    EnterpriseGateway(engine=Mock(), verifier=Mock(), audit=audit,
                                      catalog={"x": Mock()}, tenants={"t": Mock()}, max_steps=limit)
                audit.verify.assert_not_called()
