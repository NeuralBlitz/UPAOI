import unittest
from unittest.mock import MagicMock,patch
from nb_orchestrator.providers import ReadOnlyTransport,ProviderError
class StrictProviderJsonTests(unittest.TestCase):
    def test_reject_ambiguous_provider_payloads(self):
        response=MagicMock()
        response.__enter__.return_value=response
        opener=MagicMock()
        opener.open.return_value=response
        with patch("nb_orchestrator.providers.build_opener",return_value=opener):
            for payload in (b'{"id":1,"id":2}',b'{"v":NaN}',b'['*1500+b']'*1500):
                response.read.return_value=payload
                with self.assertRaises(ProviderError):
                    ReadOnlyTransport("https://api.github.com").get("/repos/a/b",{})
