"""M3.5 provider request IDs are transport observations, not independent proof.

The simulated HTTP opener has no network connectivity. These tests must never
be represented as real GitHub/Notion API integration evidence.
"""
from __future__ import annotations

import json
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from nb_orchestrator.pilot_correlation import SCHEMA, run_correlated_preflight
from nb_orchestrator.pilot_preflight import PreflightFailed
from nb_orchestrator.providers import ProviderError, ReadOnlyTransport

REPO = "NeuralBlitz/UPAOI"
PAGE = "41325ca4-47c1-81ac-82ae-e167d8fe80fd"
CANONICAL = "41325ca4-47c1-81ac-82ae-e167d8fe80fd"
ISSUER = "https://trusted-idp.example.test/"


class FakeResponse:
    def __init__(self, data, *, provider, request_id=None, status=200,
                 mime="application/json; charset=utf-8"):
        self.data = json.dumps(data).encode() if not isinstance(data, bytes) else data
        self.status = status
        header = "X-GitHub-Request-Id" if provider == "github" else "X-Notion-Request-Id"
        self.headers = {"Content-Type": mime}
        if request_id is not None:
            self.headers[header] = request_id

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, size):
        return self.data[:size]


class FakeOpener:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def open(self, request, timeout=None):
        self.requests.append((request.full_url, request.get_method(), timeout,
                              request.get_header("Authorization")))
        if not self.responses:
            raise AssertionError("unexpected simulated GET")
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class CorrelationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.pub = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(cls.key.public_key()))
        cls.pub.update({"kid": "trusted-key", "alg": "RS256", "use": "sig"})

    def setUp(self):
        now = int(time.time())
        self.claims = {"iss": ISSUER, "aud": "upaoi-alpha", "sub": "PRIVATE_USER",
                       "tenant_id": "SECRET_TENANT", "jti": "PRIVATE_JTI",
                       "iat": now, "nbf": now - 1, "exp": now + 240,
                       "scope": "github:repository:read notion:page:read"}
        self.config = {"UPAOI_OIDC_ISSUER": ISSUER,
                       "UPAOI_OIDC_AUDIENCE": "upaoi-alpha",
                       "UPAOI_OIDC_JWKS_JSON": json.dumps({"keys": [self.pub]}),
                       "UPAOI_TENANT_ID": "SECRET_TENANT",
                       "UPAOI_ALLOWED_REPO": REPO,
                       "UPAOI_ALLOWED_NOTION_PAGE": PAGE,
                       "UPAOI_GITHUB_TOKEN": "GH_SECRET_123",
                       "UPAOI_NOTION_TOKEN": "NT_SECRET_123"}
        self.config["UPAOI_OIDC_TEST_ACCESS_TOKEN"] = self.token()

    def token(self, **changes):
        return jwt.encode({**self.claims, **changes}, self.key, algorithm="RS256",
                          headers={"kid": "trusted-key"})

    def responses(self):
        return [FakeResponse({"full_name": REPO, "html_url": "https://github.com/" + REPO,
                              "default_branch": "main", "private": False,
                              "secret_unused_field": "RAW_PROVIDER_SECRET"},
                             provider="github", request_id="ABC1:1234:ABCD:0111"),
                FakeResponse({"object": "page", "id": CANONICAL,
                              "url": "https://www.notion.so/" + CANONICAL.replace("-", ""),
                              "properties": {}, "last_edited_time": "2026-11-29T00:00:00Z"},
                             provider="notion", request_id="11111111-2222-3333-4444-555555555555"),
                FakeResponse({"results": [{"type": "paragraph", "has_children": False,
                                           "paragraph": {"rich_text": [{"plain_text": "PRIVATE_DOCUMENT_BODY"}]}}],
                              "has_more": False},
                             provider="notion", request_id="aaaa1111-bbbb-2222-cccc-333333333333")]

    def run_mocked(self, responses=None, config=None):
        opener = FakeOpener(self.responses() if responses is None else responses)
        with patch("nb_orchestrator.providers.build_opener", return_value=opener):
            result = run_correlated_preflight(self.config if config is None else config)
        return result, opener

    def test_bounded_three_request_correlation(self):
        result, opener = self.run_mocked()
        self.assertEqual(result["schema"], SCHEMA)
        self.assertEqual(result["status"], "PENDING_INDEPENDENT_PROVIDER_LOG_CORRELATION")
        self.assertEqual([(x["provider"], x["operation"]) for x in result["provider_requests"]],
                         [("github", "repository.get"), ("notion", "page.get"),
                          ("notion", "blocks.children.get")])
        self.assertEqual(len(opener.requests), 3)
        self.assertTrue(all(x[1] == "GET" for x in opener.requests))
        self.assertTrue(all(x[2] == 8 for x in opener.requests))
        self.assertTrue(opener.requests[0][0].startswith("https://api.github.com/"))
        self.assertTrue(all(x[0].startswith("https://api.notion.com/") for x in opener.requests[1:]))
        self.assertFalse(result["network_log_independently_reconciled"])
        self.assertFalse(result["release_approved"])

    def test_no_content_identity_or_bearer_leakage(self):
        result, _ = self.run_mocked()
        text = json.dumps(result)
        for value in ("GH_SECRET_123", "NT_SECRET_123", "PRIVATE_USER", "PRIVATE_JTI",
                      "SECRET_TENANT", "RAW_PROVIDER_SECRET", "PRIVATE_DOCUMENT_BODY", REPO, PAGE):
            self.assertNotIn(value, text)
        self.assertEqual(len(result["provider_requests_digest"]), 64)

    def test_unauthenticated_or_wrong_scope_never_opens_connection(self):
        for config in [dict(self.config, UPAOI_OIDC_TEST_ACCESS_TOKEN="invalid-token"),
                       dict(self.config, UPAOI_TENANT_ID="OTHER_TENANT"),
                       dict(self.config, UPAOI_OIDC_TEST_ACCESS_TOKEN=self.token(scope="github:repository:read"))]:
            opener = FakeOpener(self.responses())
            with self.subTest(config=config["UPAOI_TENANT_ID"]), patch(
                    "nb_orchestrator.providers.build_opener", return_value=opener):
                with self.assertRaises(PreflightFailed):
                    run_correlated_preflight(config)
            self.assertEqual(len(opener.requests), 0)

    def test_invalid_or_missing_provider_request_id_fails_closed(self):
        for bad_id in [None, "short", "bad value with spaces", "abc\r\nHEADER:secret", "a" * 129, "🚫"]:
            responses = self.responses()
            responses[0] = FakeResponse(json.loads(responses[0].data), provider="github", request_id=bad_id)
            with self.subTest(bad_id=bad_id), self.assertRaises(PreflightFailed):
                self.run_mocked(responses)

    def test_malformed_notion_request_header_rejected(self):
        responses = self.responses()
        responses[1] = FakeResponse(json.loads(responses[1].data), provider="notion", request_id="abc")
        with self.assertRaises(PreflightFailed):
            self.run_mocked(responses)

    def test_json_content_type_required_only_in_correlation_mode(self):
        responses = self.responses()
        responses[0] = FakeResponse(json.loads(responses[0].data), provider="github",
                                    request_id="ABC1:1234:ABCD:0111", mime="text/html")
        with self.assertRaises(PreflightFailed):
            self.run_mocked(responses)

    def test_rejects_partial_content_status(self):
        responses = self.responses()
        responses[0].status = 206
        with self.assertRaises(PreflightFailed):
            self.run_mocked(responses)

    def test_403_429_redirect_and_timeout_fail_sanitized(self):
        for bad in [HTTPError("https://api.github.com", 403, "SECRET", {}, None),
                    HTTPError("https://api.github.com", 429, "SECRET", {}, None),
                    HTTPError("https://api.github.com", 302, "SECRET", {}, None),
                    URLError("SECRET_TRANSPORT_DETAIL"), TimeoutError("SECRET_TIMEOUT")]:
            with self.subTest(error=str(type(bad))), self.assertRaises(PreflightFailed) as ctx:
                self.run_mocked([bad])
            self.assertNotIn("SECRET", str(ctx.exception))

    def test_invalid_json_or_non_object_rejected(self):
        for data in [b"this is not JSON", b"[1,2]", b'"literal"']:
            responses = self.responses()
            responses[0].data = data
            with self.subTest(data=data), self.assertRaises(PreflightFailed):
                self.run_mocked(responses)

    def test_missing_provider_identity_fails(self):
        responses = self.responses()
        body = json.loads(responses[0].data)
        body["full_name"] = "Wrong/Repo"
        responses[0].data = json.dumps(body).encode()
        with self.assertRaises(PreflightFailed):
            self.run_mocked(responses)

    def test_notion_page_mismatch_fails(self):
        responses = self.responses()
        body = json.loads(responses[1].data)
        body["id"] = "99999999-9999-4999-8999-999999999999"
        responses[1].data = json.dumps(body).encode()
        with self.assertRaises(PreflightFailed):
            self.run_mocked(responses)

    def test_notional_url_allowlist_and_path_restrictions_unchanged(self):
        for url in ["https://evil.example", "https://api.github.com.evil.test"]:
            with self.assertRaises(ValueError):
                ReadOnlyTransport(url)
        t = ReadOnlyTransport("https://api.github.com")
        for path in ["/../../secret", "//evil/path", "/foo?evil=1", "relative", "/v1/foo\\bar"]:
            with self.assertRaises(ValueError):
                t.get(path, {})

    def test_notional_child_get_missing_request_id_blocks_entire_receipt(self):
        responses = self.responses()
        responses[2].headers.pop("X-Notion-Request-Id")
        with self.assertRaises(PreflightFailed):
            self.run_mocked(responses)

    def test_transport_rejects_oversized_json_without_trace(self):
        responses = self.responses()
        responses[0].data = b"{" + b"a" * 1_048_576 + b"}"
        with self.assertRaises(PreflightFailed):
            self.run_mocked(responses)

    def test_notion_legacy_request_id_fallback(self):
        responses = self.responses()
        header = responses[1].headers.pop("X-Notion-Request-Id")
        responses[1].headers["X-Request-Id"] = header
        record, _ = self.run_mocked(responses)
        self.assertEqual(record["provider_requests"][1]["provider_request_id"], header)

    def test_missing_github_token_never_dispatches(self):
        opener = FakeOpener(self.responses())
        env = {**self.config, "UPAOI_GITHUB_TOKEN": ""}
        with patch("nb_orchestrator.providers.build_opener", return_value=opener):
            with self.assertRaises(PreflightFailed):
                run_correlated_preflight(env)
        self.assertEqual(opener.requests, [])

    def test_cli_has_no_fixture_override_for_correlation(self):
        import io
        from contextlib import redirect_stderr
        from unittest.mock import patch as mock_patch
        from nb_orchestrator.cli import main
        with mock_patch("sys.argv", ["upaoi", "preflight-correlate", "--fixture"]), \
                redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as ctx:
                main()
        self.assertEqual(ctx.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
