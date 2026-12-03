import unittest
from unittest.mock import patch
from nb_orchestrator.providers import ReadOnlyTransport

class ProviderBoundsTests(unittest.TestCase):
    def test_nonfinite_and_invalid_limits(self):
        for timeout in (float("nan"), float("inf"), True, 121):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                ReadOnlyTransport("https://api.github.com", timeout_seconds=timeout)
    def test_encoded_and_fragment_paths_never_open_network(self):
        transport = ReadOnlyTransport("https://api.github.com")
        with patch("nb_orchestrator.providers.build_opener") as opener:
            for path in ("/repos/a/%2e%2e", "/repos/a/b#fragment", "/repos/a/b\n"):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    transport.get(path, {})
            opener.assert_not_called()
