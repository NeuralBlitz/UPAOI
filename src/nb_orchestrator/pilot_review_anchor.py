"""M3.8 offline, externally signed reviewer-ledger checkpoint comparison.

This does NOT provide network notarization or cross-host single-use semantics.
An independent operator must retain the most recent signed checkpoint and pin
its high-water mark beyond the verifier's writable security boundary.
"""
from __future__ import annotations

import base64
import hashlib
import os
import re
import sqlite3
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .pilot_reconciliation import DIGEST, KID, ReviewRejected, _canonical, _keys
from .pilot_review_ledger import ReviewChallengeLedger

SNAPSHOT_SCHEMA = "upaoi.m3.8.reviewer-ledger-snapshot.v1"
CHECKPOINT_SCHEMA = "upaoi.m3.8.signed-reviewer-ledger-checkpoint.v1"
CHECKPOINT_RESULT_SCHEMA = "upaoi.m3.8.review-ledger-checkpoint-verification.v1"
CHECKPOINT_DOMAIN = b"UPAOI/M3.8/EXTERNAL-REVIEW-LEDGER-CHECKPOINT/V1\n"
HASH_DOMAIN = b"UPAOI/M3.8/REVIEW-LEDGER-ROWS/V1\n"
MAX_ROWS = 50_000
MAX_AGE = 3600  # Signed snapshots are intentionally short-lived.


def _count(value: Any) -> int:
    if type(value) is not int or not 0 <= value <= MAX_ROWS:
        raise ReviewRejected("reviewer ledger count invalid")
    return value


def _timestamp(value: Any) -> int:
    if type(value) is not int or value <= 0:
        raise ReviewRejected("reviewer checkpoint timestamp invalid")
    return value


def snapshot_review_ledger(path: str | Path) -> dict[str, Any]:
    """Snapshot *all* issue and consumption rows in one SQLite read transaction.

    Only digest/counters escape. Neither raw challenge values nor provider IDs
    appear in returned evidence. This is not an immutable journal.
    """
    with ReviewChallengeLedger(path, create=False) as ledger:
        try:
            ledger._check_identity()
            conn = ledger.connection
            conn.execute("BEGIN")
            state = hashlib.sha256(HASH_DOMAIN)
            count = accepted = 0
            last = None
            rows = conn.execute(
                "SELECT challenge, issued_at, expires_at, observation_digest, "
                "source_digest, reviewer_key_id, reviewer_public_sha256, "
                "consumed_at, review_digest "
                "FROM reviewer_challenges ORDER BY challenge COLLATE BINARY"
            )
            for row in rows:
                count += 1
                if count > MAX_ROWS:
                    raise ReviewRejected("reviewer ledger exceeds snapshot limit")
                challenge, issue, expires, obs, source, kid, pub, consumed, review = row
                if (type(challenge) is not str or not DIGEST.fullmatch(challenge)
                        or (last is not None and challenge <= last)
                        or type(issue) is not int or issue <= 0
                        or type(expires) is not int or expires <= issue
                        or any(type(d) is not str or not DIGEST.fullmatch(d)
                               for d in (obs, source, pub))
                        or type(kid) is not str or not KID.fullmatch(kid)
                        or ((consumed is None) != (review is None))
                        or (consumed is not None and (
                            type(consumed) is not int or consumed < issue
                            or type(review) is not str or not DIGEST.fullmatch(review)))):
                    raise ReviewRejected("reviewer ledger contents rejected")
                if consumed is not None:
                    accepted += 1
                entry = _canonical(list(row))
                state.update(len(entry).to_bytes(4, "big"))
                state.update(entry)
                last = challenge
            conn.execute("ROLLBACK")
            ledger._check_identity()
            return {"schema": SNAPSHOT_SCHEMA,
                    "issued_count": count,
                    "accepted_count": accepted,
                    "ledger_rows_sha256": state.hexdigest(),
                    "independently_anchored": False,
                    "release_approved": False}
        except ReviewRejected:
            if ledger.connection.in_transaction:
                ledger.connection.execute("ROLLBACK")
            raise
        except (sqlite3.Error, ValueError, TypeError, OSError):
            if ledger.connection.in_transaction:
                ledger.connection.execute("ROLLBACK")
            raise ReviewRejected("reviewer ledger snapshot unavailable") from None


def checkpoint_signing_bytes(payload: dict[str, Any]) -> bytes:
    """Protocol for an *external* Ed25519 signer; no signing keys here."""
    _keys(payload, {"schema", "checkpoint_nonce", "key_id", "ledger_label",
                    "issued_at_unix", "expires_at_unix", "snapshot"})
    if payload["schema"] != SNAPSHOT_SCHEMA:
        raise ReviewRejected("checkpoint payload schema invalid")
    return CHECKPOINT_DOMAIN + _canonical(payload)


def verify_signed_checkpoint(db_path: str | Path, envelope: dict[str, Any],
                             environ: Mapping[str, str], *, now: int | None = None
                             ) -> dict[str, Any]:
    """Check current ledger against operator-pinned external signed high-water.

    This is an OFFLINE comparison. Caller must ensure the checkpoint selected
    is the most recently retained one; older valid signatures remain valid
    until expiry unless an independent high-water counter forbids them.
    """
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError:
        raise ReviewRejected("external checkpoint verifier unavailable") from None
    try:
        now_value = int(time.time()) if now is None else _timestamp(now)
        kid = environ["UPAOI_M3_REVIEW_ANCHOR_KID"]
        label = environ["UPAOI_M3_REVIEW_ANCHOR_LEDGER_LABEL"]
        encoded = environ["UPAOI_M3_REVIEW_ANCHOR_ED25519_PUBLIC_KEY_B64"]
        floor_raw = environ["UPAOI_M3_REVIEW_ANCHOR_MIN_ACCEPTED"]
        if (type(kid) is not str or not KID.fullmatch(kid)
                or type(label) is not str or not KID.fullmatch(label)
                or type(encoded) is not str or len(encoded) > 64
                or type(floor_raw) is not str
                or not re.fullmatch(r"0|[1-9][0-9]{0,4}", floor_raw)):
            raise ValueError()
        minimum = _count(int(floor_raw))
        public_bytes = base64.b64decode(encoded, validate=True)
        if len(public_bytes) != 32:
            raise ValueError()
        public_key = Ed25519PublicKey.from_public_bytes(public_bytes)
        _keys(envelope, {"schema", "payload", "signature_b64url"})
        if envelope["schema"] != CHECKPOINT_SCHEMA:
            raise ReviewRejected("external checkpoint envelope rejected")
        payload = envelope["payload"]
        _keys(payload, {"schema", "checkpoint_nonce", "key_id", "ledger_label",
                        "issued_at_unix", "expires_at_unix", "snapshot"})
        nonce = payload["checkpoint_nonce"]
        if (payload["schema"] != SNAPSHOT_SCHEMA
                or payload["key_id"] != kid or payload["ledger_label"] != label
                or type(nonce) is not str or not DIGEST.fullmatch(nonce)):
            raise ReviewRejected("external checkpoint policy rejected")
        start, end = _timestamp(payload["issued_at_unix"]), _timestamp(payload["expires_at_unix"])
        if not start - 60 <= now_value < end <= start + MAX_AGE:
            raise ReviewRejected("external checkpoint expired or invalid")
        snapshot = payload["snapshot"]
        _keys(snapshot, {"schema", "issued_count", "accepted_count",
                         "ledger_rows_sha256", "independently_anchored", "release_approved"})
        if (snapshot["schema"] != SNAPSHOT_SCHEMA
                or snapshot["independently_anchored"] is not False
                or snapshot["release_approved"] is not False
                or type(snapshot["ledger_rows_sha256"]) is not str
                or not DIGEST.fullmatch(snapshot["ledger_rows_sha256"])):
            raise ReviewRejected("checkpoint snapshot schema rejected")
        issued = _count(snapshot["issued_count"])
        consumed = _count(snapshot["accepted_count"])
        if consumed > issued or consumed < minimum:
            raise ReviewRejected("external high-water count rejected")
        signature_text = envelope["signature_b64url"]
        if (type(signature_text) is not str
                or not re.fullmatch(r"[A-Za-z0-9_-]{86}", signature_text)):
            raise ReviewRejected("external checkpoint signature encoding rejected")
        signature = base64.urlsafe_b64decode(signature_text + "==")
        public_key.verify(signature, checkpoint_signing_bytes(payload))
        actual = snapshot_review_ledger(db_path)
        if actual != snapshot:
            raise ReviewRejected("reviewer ledger differs from protected checkpoint")
    except ReviewRejected:
        raise
    except Exception:
        raise ReviewRejected("independent ledger checkpoint rejected") from None
    return {"schema": CHECKPOINT_RESULT_SCHEMA,
            "status": "EXTERNAL_SIGNED_LEDGER_CHECKPOINT_MATCH_PENDING_AUDIT",
            "checkpoint_signature_verified": True,
            "ledger_exact_state_verified": True,
            "issued_count": issued,
            "accepted_count": consumed,
            "ledger_rows_sha256": snapshot["ledger_rows_sha256"],
            "verified_at_unix": now_value,
            "external_retention_independently_proven": False,
            "distributed_single_use_proven": False,
            "provider_log_authenticity_independently_established": False,
            "release_approved": False}
