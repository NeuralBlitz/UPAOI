import unittest
from nb_orchestrator.enterprise_auth import OidcVerifier
class IssuerStructureTests(unittest.TestCase):
    def test_invalid_issuer_before_key_loading(self):
        for issuer in ("https://","https://user:pass@idp.test","https://idp.test?query=x","https://idp.test#f","https://idp.test/a b"):
            with self.assertRaisesRegex(ValueError,"OIDC issuer"):
                OidcVerifier(issuer=issuer,audience="api",jwks={})
