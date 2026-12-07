import json,unittest
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from nb_orchestrator.enterprise_auth import OidcVerifier
class JwkOperationTests(unittest.TestCase):
    def test_declared_key_ops_must_be_verify_only(self):
        k=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        public=json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(k.public_key()))
        public.update(kid="test",alg="RS256")
        args=dict(issuer="https://idp.test",audience="api")
        OidcVerifier(**args,jwks={"keys":[{**public,"key_ops":["verify"]}]})
        for ops in (["sign"],["verify","sign"],"verify",[]):
            with self.assertRaises(ValueError):
                OidcVerifier(**args,jwks={"keys":[{**public,"key_ops":ops}]})
