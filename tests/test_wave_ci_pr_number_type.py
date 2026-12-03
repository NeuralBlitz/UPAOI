import unittest
from nb_orchestrator.ci_gate import verify_ci_evidence

class CiIdentityTests(unittest.TestCase):
    def test_boolean_or_float_pr_number_is_not_identity(self):
        head, main = "a"*40, "b"*40
        for number in (True, 1.0):
            def get(path):
                if path.endswith("/pulls/1"):
                    repo = {"full_name": "NeuralBlitz/UPAOI"}
                    return {"number": number, "state": "open", "draft": False, "mergeable": True,
                            "head": {"sha": head, "repo": repo},
                            "base": {"ref": "main", "sha": main, "repo": repo}}
                if path.endswith("/heads/main"):
                    return {"object": {"sha": main}}
                self.fail("malformed identity must stop before workflow evidence")
            with self.subTest(number=number):
                self.assertEqual(verify_ci_evidence(1, head, main, get).state, "HOLD")
