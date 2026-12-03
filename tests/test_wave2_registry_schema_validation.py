import unittest
from jsonschema import SchemaError
from nb_orchestrator.models import Capability
from nb_orchestrator.registry import Registry
class RegistrySchemaTests(unittest.TestCase):
    def test_invalid_schema_does_not_register(self):
        registry=Registry()
        with self.assertRaises(SchemaError):
            registry.register(Capability("local","read","1",(),"P0",{"type":"imaginary"},{}))
        with self.assertRaises(KeyError):
            registry.get("local.read")
