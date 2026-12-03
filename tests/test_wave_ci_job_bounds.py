import unittest
from pathlib import Path
try:
    import yaml
except ImportError:
    yaml = None

@unittest.skipIf(yaml is None, "Install CI extras")
class CiJobBoundsTests(unittest.TestCase):
    def test_checkout_does_not_persist_credentials_and_job_is_bounded(self):
        path = Path(__file__).resolve().parents[1] / ".github/workflows/ci.yml"
        job = yaml.safe_load(path.read_text())["jobs"]["unit-tests"]
        self.assertEqual(job["timeout-minutes"], 15)
        checkout = next(s for s in job["steps"] if s.get("uses","").startswith("actions/checkout@"))
        self.assertIs(checkout["with"]["persist-credentials"], False)
