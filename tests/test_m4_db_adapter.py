import unittest
from unittest.mock import MagicMock
from nb_orchestrator.m4_db_adapter import JournalAdapter,TransactionRejected
class JournalAdapterTests(unittest.TestCase):
    def test_parameters_and_transaction_ownership(self):
        connection=MagicMock()
        connection.autocommit=False
        cursor=connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value=(1,)
        a=JournalAdapter(connection)
        self.assertEqual(a.append(tenant="t",run="r",expected=1,event="RECEIVED",payload={}),1)
        self.assertEqual(cursor.execute.call_args.args[1],("t","r",1,"RECEIVED","{}"))
        connection.commit.assert_not_called()
    def test_autocommit_is_rejected(self):
        connection=MagicMock()
        connection.autocommit=True
        with self.assertRaises(TransactionRejected):
            JournalAdapter(connection).append(tenant="t",run="r",expected=1,event="RECEIVED",payload={})
        connection.cursor.assert_not_called()
