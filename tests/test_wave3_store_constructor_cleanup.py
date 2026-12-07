import sqlite3,unittest
from unittest.mock import Mock,patch
from nb_orchestrator.store import Store
class ConstructorCleanupTests(unittest.TestCase):
    def test_schema_initialization_failure_closes_connection(self):
        conn=Mock()
        conn.executescript.side_effect=sqlite3.OperationalError("synthetic schema failure")
        with patch("nb_orchestrator.store.sqlite3.connect",return_value=conn):
            with self.assertRaises(sqlite3.OperationalError):
                Store()
        conn.close.assert_called_once()
