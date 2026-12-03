import unittest
from nb_orchestrator.providers import DataIntegrityError, notion_title

class NotionRichTextTests(unittest.TestCase):
    def test_bad_plain_text_is_sanitized(self):
        for bad in (None, 123, {"secret": "not text"}):
            with self.subTest(bad=bad), self.assertRaisesRegex(DataIntegrityError, "rich text malformed"):
                notion_title({"Name": {"type": "title", "title": [{"plain_text": bad}]}})
    def test_title_fragments_are_joined(self):
        self.assertEqual(notion_title({"Name": {"type": "title", "title": [{"plain_text": "A"}, {"plain_text": "B"}]}}), "AB")
