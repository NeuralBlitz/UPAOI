"""M3.7 verifier-owned, single-use offline reviewer-assertion challenge ledger.

No network, provider token, reviewer signing key or release authority is present.
A successful ledger consume authenticates one reviewer *assertion* only; it is
never proof that an original provider log is authentic or a release approval.
"""
from __future__ import annotations

import base64
import hashlib
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import time
from collections.abc import Mapping
from typing import Any

from .pilot_evidence import _expected_sources
from .pilot_reconciliation import (
    DIGEST, KID, ReviewRejected, _canonical, _validated_observation,
    verify_reviewer_attestation,
)

LEDGER_SCHEMA = "upaoi.m3.7.one-time-review-challenge.v1"
ACCEPT_SCHEMA = "upaoi.m3.7.one-time-review-acceptance.v1"
ISSUE_TTL_SECONDS = 1800


def _clock(now: int | None) -> int:
    value = int(time.time()) if now is None else now
    if type(value) is not int or value <= 0:
        raise ReviewRejected("verifier clock rejected")
    return value


def _pinned_policy(environ: Mapping[str, str]) -> tuple[str, str, str]:
    """Return only bounded digests/IDs of protected operator configuration."""
    try:
        source_digest = _expected_sources(environ)
        kid = environ["UPAOI_M3_REVIEWER_KID"]
        encoded = environ["UPAOI_M3_REVIEWER_ED25519_PUBLIC_KEY_B64"]
        if (type(kid) is not str or not KID.fullmatch(kid)
                or type(encoded) is not str or len(encoded) > 64):
            raise ValueError()
        raw = base64.b64decode(encoded, validate=True)
        if len(raw) != 32 or not DIGEST.fullmatch(source_digest):
            raise ValueError()
        return source_digest, kid, hashlib.sha256(raw).hexdigest()
    except (KeyError, TypeError, ValueError):
        raise ReviewRejected("protected reviewer policy unavailable") from None


def _path(path: str | Path, *, create: bool) -> tuple[Path, tuple[int, int]]:
    try:
        p = Path(path)
        if not p.is_absolute() or p != p.resolve(strict=False) or p.is_symlink():
            raise ValueError()
        parent = p.parent.stat()
        if (not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid()
                or parent.st_mode & 0o077):
            raise ValueError()
        flags = os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        if create:
            try:
                fd = os.open(p, flags | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                fd = os.open(p, flags)
        else:
            fd = os.open(p, flags)
        try:
            s = os.fstat(fd)
            if (not stat.S_ISREG(s.st_mode) or s.st_uid != os.getuid()
                    or s.st_mode & 0o077 or s.st_nlink != 1):
                raise ValueError()
            return p, (s.st_dev, s.st_ino)
        finally:
            os.close(fd)
    except (OSError, TypeError, ValueError):
        raise ReviewRejected("protected reviewer ledger path rejected") from None


class ReviewChallengeLedger:
    """Transactional challenge issuance and verification on one operator DB.

    Atomicity is bounded to the same SQLite file. Protect its parent directory,
    backups and database lifetime independently; no distributed replay guarantee.
    """

    def __init__(self, db_path: str | Path, *, create: bool = False):
        self.path, self._identity = _path(db_path, create=create)
        self.connection: sqlite3.Connection | None = None
        try:
            self.connection = sqlite3.connect(str(self.path), isolation_level=None,
                                              timeout=5)
            self.connection.execute("PRAGMA busy_timeout=5000")
            self.connection.execute("PRAGMA journal_mode=WAL")
            self.connection.execute("PRAGMA synchronous=FULL")
            if create:
                self.connection.execute("""
                    CREATE TABLE IF NOT EXISTS reviewer_challenges (
                        challenge TEXT PRIMARY KEY,
                        issued_at INTEGER NOT NULL,
                        expires_at INTEGER NOT NULL,
                        observation_digest TEXT NOT NULL,
                        source_digest TEXT NOT NULL,
                        reviewer_key_id TEXT NOT NULL,
                        reviewer_public_sha256 TEXT NOT NULL,
                        consumed_at INTEGER,
                        review_digest TEXT,
                        CHECK ((consumed_at IS NULL AND review_digest IS NULL)
                            OR (consumed_at IS NOT NULL AND review_digest IS NOT NULL))
                    )
                """)
            else:
                existing = self.connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='reviewer_challenges'"
                ).fetchone()
                if existing is None:
                    raise ReviewRejected("reviewer challenge ledger not initialized")
            self._check_identity()
        except ReviewRejected:
            self.close()
            raise
        except (sqlite3.Error, OSError, ValueError):
            self.close()
            raise ReviewRejected("protected reviewer ledger unavailable") from None

    def close(self) -> None:
        if self.connection is not None:
            self.connection.close()
            self.connection = None

    def __enter__(self) -> "ReviewChallengeLedger":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _check_identity(self) -> None:
        try:
            s = os.lstat(self.path)
            if (not stat.S_ISREG(s.st_mode) or s.st_uid != os.getuid()
                    or s.st_mode & 0o077 or s.st_nlink != 1
                    or (s.st_dev, s.st_ino) != self._identity):
                raise ValueError()
        except (OSError, ValueError):
            raise ReviewRejected("protected reviewer ledger replaced or unsafe") from None

    def issue(self, observation: dict[str, Any], environ: Mapping[str, str],
              *, now: int | None = None) -> dict[str, Any]:
        now = _clock(now)
        source, kid, public_sha = _pinned_policy(environ)
        observed_sha, _, _ = _validated_observation(observation, source, now)
        self._check_identity()
        for _ in range(3):
            challenge = secrets.token_hex(32)
            try:
                self.connection.execute(
                    "INSERT INTO reviewer_challenges "
                    "(challenge, issued_at, expires_at, observation_digest, source_digest, "
                    " reviewer_key_id, reviewer_public_sha256) VALUES (?,?,?,?,?,?,?)",
                    (challenge, now, now + ISSUE_TTL_SECONDS, observed_sha, source, kid, public_sha),
                )
                self._check_identity()
            except sqlite3.IntegrityError:
                continue
            except sqlite3.Error:
                raise ReviewRejected("protected reviewer ledger unavailable") from None
            return {"schema": LEDGER_SCHEMA, "challenge": challenge,
                    "issued_at_unix": now, "expires_at_unix": now + ISSUE_TTL_SECONDS,
                    "observation_sha256": observed_sha, "single_use": True,
                    "release_approved": False}
        raise ReviewRejected("verifier challenge issuance unavailable")

    def accept(self, observation: dict[str, Any], envelope: dict[str, Any],
               environ: Mapping[str, str], *, now: int | None = None
               ) -> dict[str, Any]:
        now = _clock(now)
        source, kid, public_sha = _pinned_policy(environ)
        observation_sha, _, _ = _validated_observation(observation, source, now)
        if type(envelope) is not dict or type(envelope.get("payload")) is not dict:
            raise ReviewRejected("untrusted reviewer envelope rejected")
        challenge = envelope["payload"].get("review_challenge")
        if type(challenge) is not str or not DIGEST.fullmatch(challenge):
            raise ReviewRejected("review challenge format rejected")
        # An independently pinned challenge in protected env must not be
        # silently overridden; otherwise use the *registered* challenge only.
        configured = environ.get("UPAOI_M3_REVIEW_CHALLENGE")
        if configured is not None and configured != challenge:
            raise ReviewRejected("review challenge policy mismatch")
        self._check_identity()
        try:
            self.connection.execute("BEGIN IMMEDIATE")
            row = self.connection.execute(
                "SELECT issued_at, expires_at, observation_digest, source_digest, "
                "reviewer_key_id, reviewer_public_sha256, consumed_at "
                "FROM reviewer_challenges WHERE challenge=?", (challenge,)
            ).fetchone()
            if (row is None or row[6] is not None or row[2:6] !=
                    (observation_sha, source, kid, public_sha)
                    or not row[0] <= now < row[1]):
                raise ReviewRejected("review challenge absent, expired, or already accepted")
            # A fresh signature must be issued in the verifier challenge window;
            # the M3.6 verifier separately enforces its own signed expiry.
            signed_at = envelope["payload"].get("issued_at_unix")
            if type(signed_at) is not int or not row[0] - 60 <= signed_at <= row[1]:
                raise ReviewRejected("reviewer signed report outside challenge window")
            trusted_env = dict(environ)
            trusted_env["UPAOI_M3_REVIEW_CHALLENGE"] = challenge
            verified = verify_reviewer_attestation(observation, envelope, trusted_env, now=now)
            digest = hashlib.sha256(_canonical(envelope)).hexdigest()
            updated = self.connection.execute(
                "UPDATE reviewer_challenges SET consumed_at=?, review_digest=? "
                "WHERE challenge=? AND consumed_at IS NULL AND source_digest=? "
                "AND observation_digest=? AND reviewer_key_id=? AND reviewer_public_sha256=?",
                (now, digest, challenge, source, observation_sha, kid, public_sha)
            ).rowcount
            if updated != 1:
                raise ReviewRejected("review challenge already accepted")
            self.connection.execute("COMMIT")
            self._check_identity()
        except Exception as error:
            try:
                if self.connection.in_transaction:
                    self.connection.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            if isinstance(error, ReviewRejected):
                raise
            raise ReviewRejected("protected reviewer challenge acceptance failed") from None
        return {**verified, "schema": ACCEPT_SCHEMA,
                "status": "REVIEWER_ASSERTION_VERIFIED_ONCE_PENDING_EXTERNAL_AUDIT",
                "single_use": True, "challenge_consumed": True,
                "consumed_at_unix": now, "review_envelope_sha256": digest,
                "provider_logs_directly_accessed": False,
                "provider_log_authenticity_independently_established": False,
                "release_approved": False}
