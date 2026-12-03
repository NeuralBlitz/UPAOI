"""M3.3 verifier-owned, atomic single-use challenge registration.

This local SQLite store belongs to a separate trusted operator, never to the
attesting gateway.  It prevents duplicate *acceptance* of the same receipt at
this verifier, not forgery by anyone holding the symmetric attestation key, nor
replay against a different verifier database.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import stat
import time
from collections.abc import Mapping
from typing import Any

from .pilot_evidence import (EvidenceRejected, PURPOSE, _binding_profile,
                             _canonical, _expected_sources, _key,
                             verify_configured_attestation, new_challenge)

_MAX_TTL = 300


class ChallengeLedger:
    """Exclusive-process-safe single-use challenge ledger, with no secrets stored.

    File and containing directory must be owned by the current user and private.
    The operator must back up, monitor, and restrict the containing directory.
    """

    def __init__(self, db_path: str | Path, *, create: bool = False):
        self.path = _private_database_path(db_path, create=create)
        try:
            self.connection = sqlite3.connect(str(self.path), timeout=5,
                                              isolation_level=None)
            self.connection.execute("PRAGMA busy_timeout=5000")
            self.connection.execute("PRAGMA journal_mode=WAL")
            self.connection.execute("PRAGMA synchronous=FULL")
            self.connection.execute("""
                CREATE TABLE IF NOT EXISTS verifier_challenges (
                    challenge TEXT PRIMARY KEY,
                    issued_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    source_digest TEXT NOT NULL,
                    profile_mac TEXT NOT NULL,
                    consumed_at INTEGER,
                    evidence_digest TEXT,
                    CHECK ((consumed_at IS NULL AND evidence_digest IS NULL)
                        OR (consumed_at IS NOT NULL AND evidence_digest IS NOT NULL))
                )
            """)
        except sqlite3.Error:
            self.close()
            raise EvidenceRejected("protected verifier ledger unavailable") from None

    def close(self) -> None:
        if getattr(self, "connection", None) is not None:
            self.connection.close()
            self.connection = None

    def __enter__(self) -> "ChallengeLedger":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def issue(self, *, source_digest: str, profile_mac: str,
              now: int | None = None) -> dict[str, Any]:
        now = _clock(now)
        if (not isinstance(source_digest, str) or len(source_digest) != 64
                or not isinstance(profile_mac, str) or len(profile_mac) != 64):
            raise EvidenceRejected("invalid verifier policy binding")
        for _ in range(3):
            challenge = new_challenge()
            try:
                self.connection.execute(
                    "INSERT INTO verifier_challenges (challenge,issued_at,expires_at,source_digest,profile_mac) VALUES (?,?,?,?,?)",
                    (challenge, now, now + _MAX_TTL, source_digest, profile_mac))
            except sqlite3.IntegrityError:
                continue  # practically impossible collision; never reuse
            except sqlite3.Error:
                raise EvidenceRejected("protected verifier ledger unavailable") from None
            return {"challenge": challenge, "issued_at": now,
                    "expires_at": now + _MAX_TTL, "one_time": True,
                    "purpose": PURPOSE}
        raise EvidenceRejected("unable to issue a unique verifier challenge")

    def accept(self, *, evidence: dict[str, Any], challenge: str,
               source_digest: str, profile_mac: str,
               now: int | None = None) -> dict[str, Any]:
        """Consume only after independently validating the signed evidence.

        BEGIN IMMEDIATE serializes competing verifier processes on the same DB.
        No failed verification consumes a challenge. No external side effect.
        """
        now = _clock(now)
        if not isinstance(evidence, dict) or evidence.get("challenge") != challenge:
            raise EvidenceRejected("receipt does not match registered challenge")
        try:
            digest = hashlib.sha256(_canonical(evidence)).hexdigest()
        except (TypeError, ValueError):
            raise EvidenceRejected("receipt encoding invalid") from None
        try:
            self.connection.execute("BEGIN IMMEDIATE")
            updated = self.connection.execute("""
                UPDATE verifier_challenges
                   SET consumed_at=?, evidence_digest=?
                 WHERE challenge=? AND consumed_at IS NULL
                   AND source_digest=? AND profile_mac=?
                   AND issued_at<=? AND expires_at>?
                   AND issued_at<=? AND expires_at>=?
            """, (now, digest, challenge, source_digest, profile_mac,
                  now + 30, now, evidence["issued_at"] + 30,
                  evidence["issued_at"])).rowcount
            if updated != 1:
                self.connection.execute("ROLLBACK")
                raise EvidenceRejected("challenge unknown, expired, bound elsewhere or already accepted")
            self.connection.execute("COMMIT")
        except EvidenceRejected:
            raise
        except (sqlite3.Error, KeyError, TypeError):
            try:
                self.connection.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise EvidenceRejected("protected verifier ledger unavailable") from None
        return {"accepted": True, "single_use": True,
                "accepted_at": now, "evidence_sha256": digest,
                "release_approved": False,
                "live_provider_independently_verified": False}


def _clock(now: int | None) -> int:
    if now is None:
        now = int(time.time())
    if type(now) is not int or now <= 0:
        raise EvidenceRejected("invalid verifier clock")
    return now


def _private_database_path(db_path: str | Path, *, create: bool) -> Path:
    try:
        path = Path(db_path)
        if not path.is_absolute() or str(path) == ":memory:" or path.is_symlink():
            raise ValueError()
        # Reject alias paths and symlinked directory components so sidecars also
        # stay under the operator-controlled private directory.
        if path != path.resolve(strict=False):
            raise ValueError()
        directory = path.parent
        d = directory.stat()
        if (not stat.S_ISDIR(d.st_mode) or d.st_uid != os.getuid()
                or d.st_mode & 0o077):
            raise ValueError()
        flags = os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        if create:
            try:
                fd = os.open(str(path), flags | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                fd = os.open(str(path), flags)
        else:
            fd = os.open(str(path), flags)
        try:
            f = os.fstat(fd)
            if (not stat.S_ISREG(f.st_mode) or f.st_uid != os.getuid()
                    or f.st_mode & 0o077 or f.st_nlink != 1):
                raise ValueError()
        finally:
            os.close(fd)
        return path
    except (OSError, TypeError, ValueError):
        raise EvidenceRejected("verifier database must be a private, existing operator path") from None


def issue_configured_challenge(environ: Mapping[str, str], ledger: ChallengeLedger,
                               *, now: int | None = None) -> dict[str, Any]:
    key = _key(environ.get("UPAOI_EVIDENCE_KEY_HEX", ""))
    return ledger.issue(source_digest=_expected_sources(environ),
                        profile_mac=_binding_profile(environ, key), now=now)


def verify_registered_attestation(envelope: dict[str, Any],
                                  environ: Mapping[str, str],
                                  ledger: ChallengeLedger, *, challenge: str,
                                  now: int | None = None) -> dict[str, Any]:
    """Verify signature/policy, then consume the registered challenge atomically."""
    now = _clock(now)
    result = verify_configured_attestation(envelope, environ,
                                           challenge=challenge, now=now)
    accepted = ledger.accept(evidence=envelope, challenge=challenge,
                             source_digest=result["configured_sources_digest"],
                             profile_mac=envelope["profile_mac"], now=now)
    return {**result, **accepted}
