# M3.4 — Operator-pinned OIDC signing key rotation (v0.4.6)

**Status:** implemented and unit-tested for the local internal alpha. No live IdP or provider test, security certification, tenant production deployment, or externally protected epoch floor has been demonstrated.

## Trust boundary

The `PinnedOidcKeyset` store holds **public** RSA verification keys obtained through a separate, trusted operator channel. The gateway does not download JWKS from token-supplied URLs, accept client-selected algorithms, or grant the requestor permission to rotate keys. Do **not** expose `initialize()` or `rotate()` through the public API. The operator must restrict filesystem write rights and record a change ticket and retained snapshot digest outside the host.

A keyset is validated by the existing fixed-issuer, fixed-audience RS256 `OidcVerifier`. Each public signing key must be RSA 2048-bit or stronger; a store has at most eight keys. On rotation, epochs increase by exactly one and the caller must supply the current epoch (compare-and-swap). Existing `kid` values cannot be rebound to new public key material. A normal rollover retains at least one previously trusted key, allowing an overlap period. `emergency_revoke=True` permits replacement with no old keys, revoking the old tokens on subsequent checks. Readers load the latest committed keyset for **every** token verification.

## Operator-controlled setup (test environment only)

Install the enterprise test dependencies. Create a private database directory; use a distinct file from the execution, quota, audit and challenge databases. Never put private keys, access tokens or JWTs into this SQLite store.

```python
import json
from nb_orchestrator.enterprise_keysets import PinnedOidcKeyset

issuer = "https://YOUR-IDP.example/"
audience = "upaoi-internal-alpha"
# jwks_v1 and jwks_v2 must come from an independently authenticated IdP admin channel.
with PinnedOidcKeyset("/var/lib/upaoi/oidc-keys.sqlite", issuer=issuer,
                      audience=audience, create=True) as keys:
    keys.initialize(jwks=jwks_v1, epoch=1)  # only once
    keys.rotate(jwks=jwks_v2, expected_epoch=1, new_epoch=2)
    print(keys.snapshot())  # contains public digest and epoch only
```

Provision **only** the public DB read permission to the gateway identity. In the staging gateway environment, configure:

```text
UPAOI_OIDC_ISSUER=https://YOUR-IDP.example/
UPAOI_OIDC_AUDIENCE=upaoi-internal-alpha
UPAOI_OIDC_KEYSET_DB=/var/lib/upaoi/oidc-keys.sqlite
UPAOI_OIDC_KEYSET_MIN_EPOCH=2
```

`UPAOI_OIDC_JWKS_JSON` is ignored when this mode is configured. Without `UPAOI_OIDC_KEYSET_DB`, the legacy static operator-pinned `UPAOI_OIDC_JWKS_JSON` path remains supported for backward compatibility. An absent, unreadable, aliased, world-accessible, or uninitialized keyset store fails startup. The runtime cannot create or rotate a keyset from a web request.

## Verification and open security requirements

- Verify old and new test tokens during overlap; after retire-old step, the old `kid` must return HTTP 401 and current `kid` can pass authentication. In this test suite, the authenticated token is deliberately routed to an unauthorized workflow (HTTP 403) to avoid real provider calls.
- Detect wrong issuer, wrong audience, forged signatures, stale operator epoch, duplicate `kid`, weak RSA key and corrupted stored content. The DB is an **unkeyed** public-key store, so a malicious administrator with DB write access could rewrite both keyset and checksum. Protect writer permissions independently.
- **Cross-host/restore rollback:** retain the minimum accepted epoch and keyset digest in a separately administered immutable location; configure `UPAOI_OIDC_KEYSET_MIN_EPOCH` accordingly. Restoring the DB with a lower epoch fails; restoring a forged DB with a sufficiently high epoch cannot be excluded without external digest verification and independent audit controls.
- **In-flight requests:** a request that was already authenticated before revocation may finish. Recheck authorization where required before any consequential operation. This pilot remains P0 read-only.
- **Staging acceptance still open:** run against a real IdP, verify actual JWKS rollover and provider-side logs, test credential vault rotation, TLS/egress controls, and have an independent reviewer approve release evidence.

Reference: [M3 internal-alpha issue #4](https://github.com/NeuralBlitz/UPAOI/issues/4). The repository's automated tests do not assert completion of that issue.
