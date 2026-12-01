"""M3.6 offline verifier of independently signed provider-log review assertions.

This module performs NO provider requests and grants NO execution authority.
An Ed25519 signature authenticates a separately pinned reviewer's assertion;
it cannot establish whether the reviewer actually consulted original provider logs.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time
from collections.abc import Mapping
from typing import Any

from .pilot_evidence import _expected_sources
from .pilot_correlation import SCHEMA as OBSERVATION_SCHEMA

REVIEW_SCHEMA = "upaoi.m3.6.offline-provider-review.v1"
SIGNED_SCHEMA = "upaoi.m3.6.signed-provider-review.v1"
OBSERVATION_STATUS = "PENDING_INDEPENDENT_PROVIDER_LOG_CORRELATION"
DOMAIN = b"UPAOI/M3.6/INDEPENDENT-PROVIDER-REVIEW/V1\n"
EXPECTED = (("github", "repository.get"), ("notion", "page.get"),
            ("notion", "blocks.children.get"))
MAX_AGE = 7 * 86400
MAX_REPORT_LIFETIME = 86400
MAX_EVENT_SKEW = 600
REQUEST_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9:._-]{7,127}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
KID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{2,63}\Z")


class ReviewRejected(RuntimeError):
    """Safe generic failure; no source IDs, tokens or log contents in message."""


def _canonical(value: Any) -> bytes:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False).encode("utf-8")
    except (ValueError, TypeError, OverflowError):
        raise ReviewRejected("review evidence encoding rejected") from None


def _keys(value: Any, exact: set[str]) -> None:
    if type(value) is not dict or set(value) != exact:
        raise ReviewRejected("review evidence schema rejected")


def _stamp(value: Any) -> int:
    if type(value) is not int or value <= 0:
        raise ReviewRejected("review evidence timestamp rejected")
    return value


def _sha(value: Any) -> None:
    if type(value) is not str or not DIGEST.fullmatch(value):
        raise ReviewRejected("review evidence digest rejected")


def _validated_observation(observation: dict[str, Any], source_digest: str,
                           now: int) -> tuple[str, int, list[dict[str, str]]]:
    _keys(observation, {"schema", "status", "identity_claims_verified",
                        "configured_sources_digest", "captured_at_unix", "provider_requests",
                        "provider_requests_digest", "network_log_independently_reconciled",
                        "release_approved"})
    if (observation["schema"] != OBSERVATION_SCHEMA
            or observation["status"] != OBSERVATION_STATUS
            or observation["identity_claims_verified"] is not True
            or observation["network_log_independently_reconciled"] is not False
            or observation["release_approved"] is not False
            or observation["configured_sources_digest"] != source_digest):
        raise ReviewRejected("untrusted provider observation rejected")
    captured = _stamp(observation["captured_at_unix"])
    if not now - MAX_AGE <= captured <= now + 60:
        raise ReviewRejected("provider observation outside review window")
    observed = observation["provider_requests"]
    if type(observed) is not list or len(observed) != len(EXPECTED):
        raise ReviewRejected("provider observation incomplete")
    for row, (provider, operation) in zip(observed, EXPECTED):
        _keys(row, {"provider", "operation", "provider_request_id"})
        if (row["provider"] != provider or row["operation"] != operation
                or type(row["provider_request_id"]) is not str
                or not REQUEST_ID.fullmatch(row["provider_request_id"])):
            raise ReviewRejected("provider observation operation rejected")
    if len({row["provider_request_id"] for row in observed}) != 3:
        raise ReviewRejected("duplicate observed provider request identifier")
    digest = observation["provider_requests_digest"]
    _sha(digest)
    if hashlib.sha256(_canonical(observed)).hexdigest() != digest:
        raise ReviewRejected("provider observation digest mismatch")
    return hashlib.sha256(_canonical(observation)).hexdigest(), captured, observed


def reviewer_signing_bytes(payload: dict[str, Any]) -> bytes:
    """Documented domain-separated bytes for an independent offline signing service.

    Signing authority belongs to the external reviewer, NOT the UPAOI gateway.
    This function does not validate evidence, sign anything, or access secrets.
    """
    if type(payload) is not dict or payload.get("schema") != REVIEW_SCHEMA:
        raise ReviewRejected("review payload schema rejected")
    raw = _canonical(payload)
    if len(raw) > 16_384:
        raise ReviewRejected("review payload exceeds bounded limit")
    return DOMAIN + raw


def verify_reviewer_attestation(observation: dict[str, Any], envelope: dict[str, Any],
                                environ: Mapping[str, str], *, now: int | None = None
                                ) -> dict[str, Any]:
    """Validate exact request-ID matching and independent reviewer signature.

    A correct signature authenticates an assertion only. The reviewer's
    identity, source of logs and accuracy still require independent oversight.
    """
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError:
        raise ReviewRejected("independent review verifier unavailable") from None
    try:
        now = int(time.time()) if now is None else _stamp(now)
        if type(now) is not int or now <= 0:
            raise ValueError()
        source_digest = _expected_sources(environ)
        _sha(source_digest)
        key_id = environ["UPAOI_M3_REVIEWER_KID"]
        challenge = environ["UPAOI_M3_REVIEW_CHALLENGE"]
        encoded_key = environ["UPAOI_M3_REVIEWER_ED25519_PUBLIC_KEY_B64"]
        if (type(key_id) is not str or not KID.fullmatch(key_id)
                or type(challenge) is not str or not DIGEST.fullmatch(challenge)
                or type(encoded_key) is not str or len(encoded_key) > 64):
            raise ValueError()
        public_bytes = base64.b64decode(encoded_key, validate=True)
        if len(public_bytes) != 32:
            raise ValueError()
        public = Ed25519PublicKey.from_public_bytes(public_bytes)
        observed_sha, captured, observed = _validated_observation(observation, source_digest, now)
        _keys(envelope, {"schema", "payload", "signature_b64url"})
        if envelope["schema"] != SIGNED_SCHEMA:
            raise ReviewRejected("review envelope schema rejected")
        payload = envelope["payload"]
        _keys(payload, {"schema", "reviewer_key_id", "review_challenge", "issued_at_unix",
                        "expires_at_unix", "observation_sha256", "configured_sources_digest",
                        "provider_records", "reviewer_assertion"})
        if (payload["schema"] != REVIEW_SCHEMA
                or payload["reviewer_key_id"] != key_id
                or payload["review_challenge"] != challenge
                or payload["observation_sha256"] != observed_sha
                or payload["configured_sources_digest"] != source_digest
                or payload["reviewer_assertion"] != "RECORD_MATCH_ASSERTED_NOT_PROVEN"):
            raise ReviewRejected("reviewer policy or observation binding rejected")
        issued, expires = _stamp(payload["issued_at_unix"]), _stamp(payload["expires_at_unix"])
        if (not captured <= issued <= captured + MAX_AGE
                or not issued - 60 <= now < expires
                or not issued < expires <= issued + MAX_REPORT_LIFETIME):
            raise ReviewRejected("reviewer attestation expired or invalid")
        records = payload["provider_records"]
        if type(records) is not list or len(records) != len(EXPECTED):
            raise ReviewRejected("reviewer provider records incomplete")
        for row, observed_row, (provider, operation) in zip(records, observed, EXPECTED):
            _keys(row, {"provider", "operation", "provider_request_id", "observed_at_unix",
                        "http_method", "http_status", "log_source", "log_record_sha256"})
            observed_at = _stamp(row["observed_at_unix"])
            _sha(row["log_record_sha256"])
            if (row["provider"] != provider or row["operation"] != operation
                    or row["provider_request_id"] != observed_row["provider_request_id"]
                    or row["http_method"] != "GET" or type(row["http_status"]) is not int
                    or row["http_status"] != 200
                    or row["log_source"] not in ("provider_admin_export", "provider_support_record")
                    or abs(observed_at - captured) > MAX_EVENT_SKEW):
                raise ReviewRejected("independent reviewer record mismatch")
        signature_text = envelope["signature_b64url"]
        if type(signature_text) is not str or not re.fullmatch(r"[A-Za-z0-9_-]{86}", signature_text):
            raise ReviewRejected("reviewer signature encoding invalid")
        signature = base64.urlsafe_b64decode(signature_text + "==")
        if len(signature) != 64:
            raise ReviewRejected("reviewer signature length invalid")
        public.verify(signature, reviewer_signing_bytes(payload))
    except ReviewRejected:
        raise
    except Exception:
        # Never include upstream cryptographic or input-derived error text.
        raise ReviewRejected("independent provider review rejected") from None
    return {"schema": "upaoi.m3.6.review-verification-result.v1",
            "status": "REVIEWER_ASSERTION_VERIFIED_PENDING_EXTERNAL_AUDIT",
            "reviewer_signature_verified": True,
            "asserted_records_matched": len(EXPECTED),
            "observation_sha256": observed_sha,
            "review_assertion_sha256": hashlib.sha256(_canonical(payload)).hexdigest(),
            "verified_at_unix": now,
            "provider_logs_directly_accessed": False,
            "provider_log_authenticity_independently_established": False,
            "single_use": False,
            "release_approved": False}


def _unique_object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ReviewRejected("duplicate JSON object field rejected")
        result[key] = value
    return result


def read_private_evidence_json(filename: str, *, max_bytes: int = 32_768) -> dict[str, Any]:
    """Bounded, owner-private input; follows no symlinks, including parent dirs."""
    try:
        path = Path(filename)
        if not path.is_absolute() or path != path.resolve(strict=True):
            raise ValueError()
        fd = os.open(str(path), os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_mode & 0o077 or info.st_size > max_bytes):
                raise ValueError()
            with os.fdopen(fd, "rb", closefd=False) as stream:
                raw = stream.read(max_bytes + 1)
            if len(raw) > max_bytes:
                raise ValueError()
        finally:
            os.close(fd)
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object_pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
        if type(data) is not dict:
            raise ValueError()
        return data
    except (OSError, ValueError, TypeError, UnicodeError, json.JSONDecodeError, ReviewRejected):
        raise ReviewRejected("protected reviewer evidence file rejected") from None
