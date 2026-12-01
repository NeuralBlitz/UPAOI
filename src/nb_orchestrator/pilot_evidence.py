"""M3.2 operator-controlled, short-lived evidence for read-only provider preflight.

An HMAC protects local process assertions against modification. It is *not*
independent evidence of provider availability, audit immutability, or deployment
approval. A trusted operator must control both the evidence key and challenge.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import time
from collections.abc import Mapping
from typing import Any, Callable

from .pilot_preflight import PreflightFailed, run_configured_preflight
from .providers import canonical_page_id

SCHEMA = "upaoi.m3.readonly-attestation.v1"
PURPOSE = "operator-process-attestation-not-independent-provider-proof"
_CHALLENGE = re.compile(r"[0-9a-f]{32,128}\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")
_MAX_TTL = 300
_RECEIPT_FIELDS = frozenset({
    "status", "identity", "github", "notion", "configured_sources_digest",
    "claims_verified", "content_claims_independently_verified", "release_approved",
})


class EvidenceRejected(Exception):
    """Untrusted evidence, configuration or token; exception text never echoes input."""


def new_challenge() -> str:
    """Generate a fresh 256-bit verifier challenge, stored outside the service."""
    return secrets.token_hex(32)


def _canonical(obj: dict[str, Any]) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def _key(value: str | bytes) -> bytes:
    try:
        result = bytes.fromhex(value) if isinstance(value, str) else value
        if not isinstance(result, bytes) or len(result) < 32 or len(result) > 128:
            raise ValueError()
    except (ValueError, TypeError):
        raise EvidenceRejected("invalid protected evidence signing configuration") from None
    return result


def _safe_receipt(receipt: dict[str, Any]) -> bool:
    if not isinstance(receipt, dict) or set(receipt) != _RECEIPT_FIELDS:
        return False
    return (receipt["status"] == "READ_ONLY_SOURCES_REACHED"
            and receipt["identity"] == "pinned_jwks_signed_token"
            and receipt["claims_verified"] is True
            and receipt["content_claims_independently_verified"] is False
            and receipt["release_approved"] is False
            and isinstance(receipt["configured_sources_digest"], str)
            and _DIGEST.fullmatch(receipt["configured_sources_digest"]) is not None
            and receipt["github"] == {"identity_match": True, "operation": "GET repository"}
            and receipt["notion"] == {"identity_match": True,
                                     "operation": "GET page and bounded child blocks"})


def _binding_profile(environ: Mapping[str, str], key: bytes) -> str:
    try:
        profile = {"issuer": environ["UPAOI_OIDC_ISSUER"],
                   "audience": environ["UPAOI_OIDC_AUDIENCE"],
                   "tenant": environ["UPAOI_TENANT_ID"]}
        if not all(isinstance(value, str) and value for value in profile.values()):
            raise ValueError()
        return hmac.new(key, b"UPAOI-M3-PROFILE\x00" + _canonical(profile),
                        hashlib.sha256).hexdigest()
    except (KeyError, TypeError, ValueError):
        raise EvidenceRejected("trusted identity profile configuration invalid") from None


def _expected_sources(environ: Mapping[str, str]) -> str:
    try:
        repo = environ["UPAOI_ALLOWED_REPO"]
        owner, name = repo.split("/")
        if not owner or not name or len(repo) > 150:
            raise ValueError()
        page = canonical_page_id(environ["UPAOI_ALLOWED_NOTION_PAGE"])
        raw = json.dumps({"repo": repo, "page": page}, sort_keys=True,
                         separators=(",", ":"))
        return hashlib.sha256(raw.encode()).hexdigest()
    except (ValueError, KeyError, TypeError, AttributeError):
        raise EvidenceRejected("trusted source configuration invalid") from None


def attest_configured_preflight(environ: Mapping[str, str], *, challenge: str,
                                github_reader: Callable | None = None,
                                notion_reader: Callable | None = None,
                                now: int | None = None) -> dict[str, Any]:
    """Authenticate, execute bounded read-only preflight, and sign a process receipt.

    No fake/fixture mode exists on this entry point. Caller injected readers
    are useful for offline tests but are NOT independently verified live reads.
    """
    if not isinstance(challenge, str) or _CHALLENGE.fullmatch(challenge) is None:
        raise EvidenceRejected("invalid verifier challenge")
    secret = _key(environ.get("UPAOI_EVIDENCE_KEY_HEX", ""))
    other = environ.get("UPAOI_AUDIT_KEY_HEX", "")
    if other and hmac.compare_digest(environ["UPAOI_EVIDENCE_KEY_HEX"].lower(), other.lower()):
        raise EvidenceRejected("audit and evidence signing keys must be distinct")
    if now is None:
        now = int(time.time())
    if type(now) is not int or now <= 0:
        raise EvidenceRejected("invalid trusted clock")
    try:
        receipt = run_configured_preflight(environ, github_reader=github_reader,
                                           notion_reader=notion_reader)
    except PreflightFailed:
        raise EvidenceRejected("configured read-only preflight did not pass") from None
    if not _safe_receipt(receipt):
        raise EvidenceRejected("configured preflight did not produce trusted receipt")
    binding = _binding_profile(environ, secret)
    body = {"schema": SCHEMA, "purpose": PURPOSE, "challenge": challenge,
            "issued_at": now, "expires_at": now + _MAX_TTL,
            "profile_mac": binding, "receipt": receipt}
    signature = hmac.new(secret, b"UPAOI-M3-EVIDENCE\x00" + _canonical(body),
                         hashlib.sha256).hexdigest()
    return {**body, "evidence_mac": signature}


def verify_preflight_attestation(envelope: dict[str, Any], *, signing_key: str | bytes,
                                 challenge: str, now: int | None = None,
                                 source_digest: str | None = None,
                                 profile_mac: str | None = None) -> dict[str, Any]:
    """Verify signer possession and freshness; never claim independent live proof."""
    secret = _key(signing_key)
    if now is None:
        now = int(time.time())
    if (type(now) is not int or not isinstance(challenge, str)
            or _CHALLENGE.fullmatch(challenge) is None):
        raise EvidenceRejected("invalid evidence verification configuration")
    if (not isinstance(envelope, dict)
            or set(envelope) != {"schema", "purpose", "challenge", "issued_at",
                                     "expires_at", "profile_mac", "receipt", "evidence_mac"}
            or envelope["schema"] != SCHEMA or envelope["purpose"] != PURPOSE
            or envelope["challenge"] != challenge
            or type(envelope["issued_at"]) is not int
            or type(envelope["expires_at"]) is not int
            or not 0 < envelope["expires_at"] - envelope["issued_at"] <= _MAX_TTL
            or envelope["issued_at"] > now + 30 or now >= envelope["expires_at"]
            or not isinstance(envelope["profile_mac"], str)
            or _DIGEST.fullmatch(envelope["profile_mac"]) is None
            or not isinstance(envelope["evidence_mac"], str)
            or _DIGEST.fullmatch(envelope["evidence_mac"]) is None
            or not _safe_receipt(envelope["receipt"])):
        raise EvidenceRejected("evidence expired or structurally invalid")
    if (source_digest is not None and envelope["receipt"]["configured_sources_digest"] != source_digest
            or profile_mac is not None and envelope["profile_mac"] != profile_mac):
        raise EvidenceRejected("evidence not bound to approved configuration")
    body = {key: value for key, value in envelope.items() if key != "evidence_mac"}
    try:
        computed = hmac.new(secret, b"UPAOI-M3-EVIDENCE\x00" + _canonical(body),
                            hashlib.sha256).hexdigest()
    except (ValueError, TypeError):
        raise EvidenceRejected("evidence encoding invalid") from None
    if not hmac.compare_digest(computed, envelope["evidence_mac"]):
        raise EvidenceRejected("evidence signature invalid")
    return {"valid": True, "purpose": PURPOSE,
            "configured_sources_digest": envelope["receipt"]["configured_sources_digest"],
            "expires_at": envelope["expires_at"], "release_approved": False,
            "live_provider_independently_verified": False}


def verify_configured_attestation(envelope: dict[str, Any],
                                  environ: Mapping[str, str], *,
                                  challenge: str, now: int | None = None) -> dict[str, Any]:
    """Verify with operator-pinned source policy and identity configuration.

    No bearer JWT or provider credentials are needed to verify the integrity
    of a previously generated receipt. Use a *different* operator-controlled
    trust domain to evaluate the receipt, not the producing service itself.
    """
    key = _key(environ.get("UPAOI_EVIDENCE_KEY_HEX", ""))
    return verify_preflight_attestation(
        envelope, signing_key=key, challenge=challenge, now=now,
        source_digest=_expected_sources(environ),
        profile_mac=_binding_profile(environ, key))
