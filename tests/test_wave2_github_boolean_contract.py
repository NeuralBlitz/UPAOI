import unittest
from nb_orchestrator.providers import GithubRepositoryReader,DataIntegrityError
class GithubMetadataTests(unittest.TestCase):
    def test_visibility_does_not_coerce_strings_or_missing_fields(self):
        good={"full_name":"a/b","html_url":"https://github.com/a/b","default_branch":"main","private":False,"archived":False}
        for payload in ({**good,"private":"false"},{**good,"archived":1},{k:v for k,v in good.items() if k!="private"}):
            reader=GithubRepositoryReader({"a/b"},transport=lambda *args:payload)
            with self.assertRaises(DataIntegrityError):
                reader({"owner":"a","repo":"b"})
