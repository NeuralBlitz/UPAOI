import unittest
from nb_orchestrator.models import Capability
from nb_orchestrator.registry import Registry

class RegistryIsolationTests(unittest.TestCase):
    def test_schema_mutations_do_not_change_registered_contract(self):
        schema = {"type": "object", "properties": {"v": {"type": "string"}}}
        registry = Registry()
        registry.register(Capability("local", "read", "1", ("read",), "P0", schema, {}))
        schema["properties"]["v"]["type"] = "integer"
        registry.get("local.read").input_schema.clear()
        registry.suggest({"read"}, {"local.read"})[0].input_schema.clear()
        self.assertEqual(registry.get("local.read").input_schema["properties"]["v"]["type"], "string")
