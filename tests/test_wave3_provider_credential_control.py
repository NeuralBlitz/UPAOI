import unittest
from unittest.mock import Mock
from nb_orchestrator.providers import GithubRepositoryReader,NotionPageReader,AuthorizationError
class ProviderCredentialTests(unittest.TestCase):
    def test_control_characters_rejected_before_transport(self):
        p="41325ca4-47c1-81ac-82ae-e167d8fe80fd"
        for token in ("abc\r\nX-Test: bad","abc def","x"*8193):
            transport=Mock()
            with self.assertRaises(AuthorizationError):
                GithubRepositoryReader({"a/b"},transport=transport,token_getter=lambda:token)({"owner":"a","repo":"b"})
            with self.assertRaises(AuthorizationError):
                NotionPageReader({p},transport=transport,token_getter=lambda:token)({"page_id":p})
            transport.assert_not_called()
