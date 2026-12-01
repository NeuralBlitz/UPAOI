"""Operator-controlled, versioned OIDC public keysets for the read-only alpha.

Keysets are supplied through a trusted administrative channel, never obtained
from a bearer header or URL. SQLite is only a local integrity/rollback *aid*;
a separate operator-held epoch floor is needed across disaster recovery.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import threading
from typing import Any

from .enterprise_auth import OidcVerifier, VerifiedIdentity


class KeysetRejected(RuntimeError):
    """Deliberately non-revealing keyset configuration or policy failure."""


def _public_keyset(issuer: str, audience: str, jwks: dict[str, Any]) -> tuple[str, str]:
    try:
        if not isinstance(jwks, dict) or set(jwks) != {"keys"}:
            raise ValueError()
        if not isinstance(jwks["keys"], list) or not 1 <= len(jwks["keys"]) <= 8:
            raise ValueError()
        verifier = OidcVerifier(issuer=issuer, audience=audience, jwks=jwks)
        if any(getattr(key, "key_size", 0) < 2048 for key in verifier._keys.values()):
            raise ValueError()
        canonical = json.dumps(jwks, sort_keys=True, separators=(",", ":"), allow_nan=False)
        return canonical, hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    except Exception:
        raise KeysetRejected("invalid operator-pinned public signing keyset") from None


def _safe_path(path: str | Path, *, create: bool) -> Path:
    try:
        p = Path(path)
        if not p.is_absolute() or p.is_symlink():
            raise ValueError()
        if not p.parent.is_dir() or (p.parent.stat().st_mode & stat.S_IWOTH):
            raise ValueError()
        if p.exists():
            meta = p.stat()
            if not stat.S_ISREG(meta.st_mode) or meta.st_mode & 0o077:
                raise ValueError()
        elif not create:
            raise ValueError()
        return p
    except (ValueError, OSError, TypeError):
        raise KeysetRejected("unsafe or missing operator keyset database") from None


class PinnedOidcKeyset:
    """Stored public JWKS with atomic, monotone operator-controlled revisions.

    The writer must be accessible only to the independent IdP administrator.
    Application requests use verify() only, never initialize() or rotate().
    Epoch floors MUST be preserved outside this database for restore safety.
    """

    def __init__(self, path: str | Path, *, issuer: str, audience: str,
                 create: bool = False, minimum_epoch: int = 1):
        if type(minimum_epoch) is not int or minimum_epoch < 1:
            raise KeysetRejected("invalid trusted keyset epoch floor")
        self.issuer, self.audience, self.minimum_epoch = issuer, audience, minimum_epoch
        self.path = _safe_path(path, create=create)
        if create and not self.path.exists():
            # Refuse pre-existing symlinks and restrict the database from first creation.
            try:
                fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
                os.close(fd)
            except OSError:
                raise KeysetRejected("operator keyset database could not be initialized") from None
        self.path = _safe_path(self.path, create=False)
        try:
            self._lock = threading.RLock()
            self._stat = self.path.stat()
            self.db = sqlite3.connect(str(self.path), timeout=5, isolation_level=None,
                                      check_same_thread=False)
            self.db.execute("PRAGMA busy_timeout=5000")
            if create:
                self.db.execute("CREATE TABLE IF NOT EXISTS trusted_jwks ("
                                "singleton INTEGER PRIMARY KEY CHECK (singleton = 1), "
                                "epoch INTEGER NOT NULL, issuer TEXT NOT NULL, "
                                "audience TEXT NOT NULL, jwks TEXT NOT NULL, digest TEXT NOT NULL)")
            if self._read() is None and not create:
                raise KeysetRejected("trusted operator keyset is not initialized")
        except KeysetRejected:
            self.db.close()
            raise
        except (sqlite3.Error, OSError):
            self.db.close()
            raise KeysetRejected("operator keyset store unavailable") from None

    def close(self) -> None:
        with self._lock:
            self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _read(self) -> tuple[int, str, str] | None:
        with self._lock:
            return self._read_locked()

    def _read_locked(self) -> tuple[int, str, str] | None:
        try:
            meta = self.path.stat()
            if (meta.st_dev != self._stat.st_dev or meta.st_ino != self._stat.st_ino
                    or meta.st_mode & 0o077):
                raise KeysetRejected("operator keyset file changed unexpectedly")
        except OSError:
            raise KeysetRejected("operator keyset file unavailable") from None
        try:
            row = self.db.execute("SELECT epoch, issuer, audience, jwks, digest "
                                  "FROM trusted_jwks WHERE singleton=1").fetchone()
        except sqlite3.OperationalError as exc:
            if "no such table" in str(exc).lower():
                raise KeysetRejected("trusted keyset schema missing") from None
            raise KeysetRejected("operator keyset store unavailable") from None
        if row is None:
            return None
        epoch, issuer, audience, raw, digest = row
        if (type(epoch) is not int or epoch < self.minimum_epoch or issuer != self.issuer
                or audience != self.audience or not isinstance(raw, str)
                or not isinstance(digest, str)):
            raise KeysetRejected("trusted keyset policy or epoch mismatch")
        try:
            jwks = json.loads(raw)
        except (ValueError, TypeError):
            raise KeysetRejected("trusted keyset integrity check failed") from None
        canonical, valid_digest = _public_keyset(issuer, audience, jwks)
        if canonical != raw or valid_digest != digest:
            raise KeysetRejected("trusted keyset integrity check failed")
        return epoch, raw, digest

    def snapshot(self) -> dict[str, Any]:
        current = self._read()
        if current is None:
            raise KeysetRejected("operator keyset is not initialized")
        epoch, _, digest = current
        return {"epoch": epoch, "digest": digest, "keyset_loaded": True,
                "independently_anchored": False}

    def initialize(self, *, jwks: dict[str, Any], epoch: int = 1) -> dict[str, Any]:
        with self._lock:
            if type(epoch) is not int or epoch < self.minimum_epoch:
                raise KeysetRejected("trusted keyset epoch below operator floor")
            raw, digest = _public_keyset(self.issuer, self.audience, jwks)
            try:
                self.db.execute("BEGIN IMMEDIATE")
                if self._read() is not None:
                    raise KeysetRejected("trusted keyset already initialized")
                self.db.execute("INSERT INTO trusted_jwks VALUES (1, ?, ?, ?, ?, ?)",
                                (epoch, self.issuer, self.audience, raw, digest))
                self.db.execute("COMMIT")
            except Exception:
                if self.db.in_transaction:
                    self.db.execute("ROLLBACK")
                raise KeysetRejected("trusted keyset initialization denied") from None
            return self.snapshot()

    def rotate(self, *, jwks: dict[str, Any], expected_epoch: int,
               new_epoch: int, emergency_revoke: bool = False) -> dict[str, Any]:
        with self._lock:
            """CAS rotation: preserve at least one old kid unless explicit emergency.

            Same kid MUST retain identical key material (prevent kid substitution).
            Emergency rotation can revoke all previous kids. No external side effects.
            """
            if (type(expected_epoch) is not int or type(new_epoch) is not int
                    or new_epoch != expected_epoch + 1 or type(emergency_revoke) is not bool):
                raise KeysetRejected("invalid keyset rotation epoch")
            raw, digest = _public_keyset(self.issuer, self.audience, jwks)
            try:
                self.db.execute("BEGIN IMMEDIATE")
                old = self._read()
                if old is None or old[0] != expected_epoch or old[2] == digest:
                    raise KeysetRejected("stale or unchanged keyset rotation")
                previous = {k["kid"]: k for k in json.loads(old[1])["keys"]}
                replacement = {k["kid"]: k for k in jwks["keys"]}
                for kid in previous.keys() & replacement.keys():
                    if previous[kid] != replacement[kid]:
                        raise KeysetRejected("signing key ID cannot be rebound")
                if not emergency_revoke and not (previous.keys() & replacement.keys()):
                    raise KeysetRejected("keyset rollover requires a retained signing key")
                self.db.execute("UPDATE trusted_jwks SET epoch=?, jwks=?, digest=? WHERE singleton=1",
                                (new_epoch, raw, digest))
                self.db.execute("COMMIT")
            except Exception:
                if self.db.in_transaction:
                    self.db.execute("ROLLBACK")
                raise KeysetRejected("operator signing keyset rotation denied") from None
            return self.snapshot()

    def verify(self, token: str) -> VerifiedIdentity:
        with self._lock:
            current = self._read()
            if current is None:
                raise KeysetRejected("trusted keyset uninitialized")
            # Read latest operator state on EACH request; no stale in-memory key cache.
            return OidcVerifier(issuer=self.issuer, audience=self.audience,
                                jwks=json.loads(current[1])).verify(token)
