import unittest
from nb_orchestrator.m4_page_cursor import issue,verify
class CursorTests(unittest.TestCase):
    def test_binding_and_tamper(self):
        key=b"k"*32
        token=issue(key,"a","r",12)
        self.assertEqual(verify(key,token,"a","r"),12)
        for args in ((key,token,"b","r"),(key,token,"a","x"),(b"x"*32,token,"a","r"),(key,"!"+token,"a","r")):
            with self.assertRaises(ValueError):
                verify(*args)
