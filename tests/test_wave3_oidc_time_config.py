import unittest
from nb_orchestrator.enterprise_auth import OidcVerifier
class OidcTimeBounds(unittest.TestCase):
    def test_invalid_policy_rejected_before_key_load(self):
        for kwargs in ({"leeway_seconds":True},{"leeway_seconds":1.5},{"max_token_lifetime":30.5}):
            with self.assertRaisesRegex(ValueError,"validity bounds"):
                OidcVerifier(issuer="https://issuer.test",audience="api",jwks={},**kwargs)
