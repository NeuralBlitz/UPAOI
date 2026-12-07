import unittest
from nb_orchestrator.providers import NotionPageReader,DataIntegrityError
class NotionPageBoundsTests(unittest.TestCase):
    def test_oversized_page_rejected(self):
        page="41325ca4-47c1-81ac-82ae-e167d8fe80fd"
        def transport(path,*args):
            if "/children" in path:
                return {"results":[{}]*26}
            return {"id":page,"object":"page"}
        reader=NotionPageReader({page},transport=transport,token_getter=lambda:"test")
        with self.assertRaises(DataIntegrityError):
            reader({"page_id":page})
