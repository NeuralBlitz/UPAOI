import unittest
from unittest.mock import Mock
from nb_orchestrator.enterprise_gateway import EnterpriseGateway,TenantPolicy
from nb_orchestrator.models import Workflow,Step
class ChangingCatalog(dict):
    def __deepcopy__(self,memo):
        return {"invalid key":next(iter(self.values()))}
class CatalogValidationTests(unittest.TestCase):
    def test_validate_copied_catalog(self):
        flow=Workflow("x","1",(Step("s","local.read","1","a"),))
        with self.assertRaisesRegex(ValueError,"invalid server workflow key"):
            EnterpriseGateway(engine=Mock(),verifier=Mock(),audit=Mock(),
                catalog=ChangingCatalog({"valid":flow}),tenants={"t":TenantPolicy(frozenset(),frozenset(),frozenset())})
