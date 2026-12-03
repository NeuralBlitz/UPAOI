import unittest
from concurrent.futures import ThreadPoolExecutor
from nb_orchestrator.m4_telemetry import Metrics
class MetricsTests(unittest.TestCase):
    def test_fixed_labels_and_concurrency(self):
        m=Metrics()
        with ThreadPoolExecutor(max_workers=8) as p:
            list(p.map(lambda _:m.record("lease","ok"),range(100)))
        self.assertEqual(m.snapshot(),[{"operation":"lease","outcome":"ok","count":100}])
        with self.assertRaises(ValueError):
            m.record("tenant-secret","ok")
