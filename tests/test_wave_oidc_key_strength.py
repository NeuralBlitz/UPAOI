import json
import unittest
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from nb_orchestrator.enterprise_auth import OidcVerifier

class KeyStrengthTests(unittest.TestCase):
    def test_weak_rsa_rejected(self):
        key = rsa.generate_private_key(public_exponent=65537, key_size=1024)
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
        jwk.update(kid="weak", alg="RS256")
        with self.assertRaises(ValueError):
            OidcVerifier(issuer="https://issuer.example", audience="api", jwks={"keys":[jwk]})
    def test_excessive_key_count_rejected(self):
        with self.assertRaises(ValueError):
            OidcVerifier(issuer="https://issuer.example", audience="api", jwks={"keys":[{}]*65})
