import tempfile
import unittest
from pathlib import Path
from nb_orchestrator.enterprise_app import _validate_storage_paths

class PilotPathSafetyTests(unittest.TestCase):
    def test_directory_and_symlink_parent_denied(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root / "real"
            real.mkdir()
            alias = root / "alias"
            alias.symlink_to(real, target_is_directory=True)
            for bad in (real, alias / "db.sqlite"):
                with self.assertRaises(ValueError):
                    _validate_storage_paths([str(bad), str(root / "audit")])
            _validate_storage_paths([str(real / "db.sqlite"), str(root / "audit")])
