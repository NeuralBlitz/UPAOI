import tempfile,unittest
from pathlib import Path
from nb_orchestrator.enterprise_app import build_app_from_environment
class AnchorAliasTests(unittest.TestCase):
    def test_anchor_cannot_be_same_path_as_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            env={"UPAOI_OIDC_ISSUER":"https://idp.test","UPAOI_OIDC_AUDIENCE":"api","UPAOI_OIDC_JWKS_JSON":"{}",
                 "UPAOI_AUDIT_KEY_HEX":"00"*32,"UPAOI_TENANT_ID":"a","UPAOI_ALLOWED_REPO":"NeuralBlitz/UPAOI",
                 "UPAOI_ALLOWED_NOTION_PAGE":"41325ca4-47c1-81ac-82ae-e167d8fe80fd",
                 "UPAOI_EXECUTION_DB":str(p/"exec"),"UPAOI_AUDIT_DB":str(p/"audit"),
                 "UPAOI_ADMISSION_DB":str(p/"quota"),"UPAOI_EXTERNAL_AUDIT_ANCHOR_FILE":str(p/"audit")}
            with self.assertRaisesRegex(ValueError,"distinct absolute physical paths"):
                build_app_from_environment(env)
            self.assertFalse((p/"audit").exists())
