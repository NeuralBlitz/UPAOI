"""M3.5 controlled staging provider request correlation (no production approval).

Provider request IDs are opaque *process observations*, never independent proof
of external access. After a read-only smoke, an operator must reconcile IDs
with independent IdP, GitHub and Notion service logs before accepting M3.

This entry point permits no injected reader or arbitrary API hostname; tests
mock Python's network opener and are explicitly synthetic.
"""
from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Mapping
from typing import Any

from .pilot_preflight import PreflightFailed, run_configured_preflight
from .providers import GithubRepositoryReader, NotionPageReader, ReadOnlyTransport, canonical_page_id

SCHEMA = "upaoi.m3.5.provider-request-correlation.v1"
_EXPECTED = (("github", "repository.get"), ("notion", "page.get"),
             ("notion", "blocks.children.get"))


def run_correlated_preflight(environ: Mapping[str, str]) -> dict[str, Any]:
    """Authenticate first, perform fixed GET operations, preserve bounded IDs.

    No fixture/reader injection is exposed. Provider logs and a distinct
    reviewer are still essential: response headers can be fabricated by a
    compromised gateway or test network, and this output is not signed.
    """
    observed: list[dict[str, str]] = []

    def capture(provider: str, operation: str, request_id: str) -> None:
        if len(observed) >= len(_EXPECTED):
            raise ValueError("unexpected additional correlation response")
        if (provider, operation) != _EXPECTED[len(observed)]:
            raise ValueError("out-of-order provider correlation response")
        observed.append({"provider": provider, "operation": operation,
                         "provider_request_id": request_id})

    try:
        repo = environ["UPAOI_ALLOWED_REPO"]
        page = canonical_page_id(environ["UPAOI_ALLOWED_NOTION_PAGE"])
        # These fixed hosts, strict request-ID headers, and the no-redirect
        # transport remain enforced even with hostile source configuration.
        github = GithubRepositoryReader(
            {repo}, transport=ReadOnlyTransport("https://api.github.com", trace_sink=capture).get,
            token_getter=lambda: environ["UPAOI_GITHUB_TOKEN"])
        notion = NotionPageReader(
            {page}, transport=ReadOnlyTransport("https://api.notion.com", trace_sink=capture).get,
            token_getter=lambda: environ["UPAOI_NOTION_TOKEN"])
        receipt = run_configured_preflight(
            environ, github_reader=github, notion_reader=notion)
        if (len(observed) != len(_EXPECTED)
                or receipt.get("status") != "READ_ONLY_SOURCES_REACHED"):
            raise ValueError("provider correlation incomplete")
    except Exception:
        # Never reveal opaque API response bodies, credentials, paths, or JWTs.
        raise PreflightFailed("read-only provider correlation preflight failed") from None

    # Request IDs are operational metadata; store the output privately. No
    # raw content, access tokens, JWT claims, or request source URLs are included.
    canonical = json.dumps(observed, sort_keys=True, separators=(",", ":"))
    return {"schema": SCHEMA,
            "status": "PENDING_INDEPENDENT_PROVIDER_LOG_CORRELATION",
            "identity_claims_verified": True,
            "configured_sources_digest": receipt["configured_sources_digest"],
            "captured_at_unix": int(time.time()),
            "provider_requests": observed,
            "provider_requests_digest": hashlib.sha256(canonical.encode()).hexdigest(),
            "network_log_independently_reconciled": False,
            "release_approved": False}
