import os
import tempfile
import unittest
from pathlib import Path
from nb_orchestrator.pilot_challenges import ChallengeLedger, EvidenceRejected

class VerifierHardlinkTests(unittest.TestCase):
    def test_hardlinked_ledger_is_denied(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "challenges.db"
            with ChallengeLedger(path, create=True):
                pass
            os.link(path, Path(tmp) / "alias.db")
            with self.assertRaises(EvidenceRejected):
                ChallengeLedger(path)
