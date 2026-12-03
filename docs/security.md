# UPAOI v0.3 threat model and security limitations

**Assets:** provider credentials, tenant-scoped task context, principal identity, audit history, SQLite execution results, approval evidence and agent outputs.

**Adversarial inputs:** crafted task envelopes, fake identities, forged provider responses, malicious source documents, output schema violations, duplicate IDs, crash windows and prompt injection.

| Threat | Current control | Remaining production gap |
| --- | --- | --- |
| Replay across principals | request IDs bound to `principal_id`; denies mismatch without outputs | trusted login and tenant ACLs; self-asserted CLI principal is not authentication |
| Unauthorized tool/agent | exact worker capability allowlists and requested grants | identity-bound grants from gateway |
| Cross-source leakage | exact allowlisted source refs and data classifications | tenant-level source authorization and redaction |
| Agent payload injection | JSON-only bounded context, schema validation, no `eval` | sandboxed real model/tool runtime and output policy |
| Reviewer self-approval | separately registered reviewer required | independent review model and attested provenance |
| Concurrent replay | SQLite atomic request claims | distributed leases with fencing and supervised recovery |
| Abandoned worker | claim persists, fail closed | operator-confirmed termination and auditable claim release |
| Schema-driven log leakage | generic validation error log, avoid raw secret values | encrypted audit sink and comprehensive redaction |
| Unknown GitHub/Notion source | exact allowlist before outgoing GET | vault, egress firewall and source ACL service |
| Unexpected redirects | fixed HTTPS hosts and redirects denied | network sandbox and DNS policy |
| Ambiguous external write | incomplete consequential steps quarantined | transactional outbox, provider receipts and reconciliation |
| SQLite tampering | application-level event append | tamper-evident external audit logs |

**Do not deploy the present `Engine` as a public execution endpoint.** The `approvals` argument is a set of caller-supplied capability IDs, not signed user consent, and `principal_id` is currently a trusted-host assertion rather than validated authentication. External write operations are not production safe.

**Migration note:** v0.3 adds principal and claim columns to existing `executions`. Old requests without a principal are deliberately inaccessible to all callers until safely migrated by an administrator. An abandoned claim must not be cleared while the old worker may still be alive.

## v0.4 enterprise gateway additions (development branch)

The optional ASGI pilot admission layer authenticates **RS256 JWTs against operator-pinned public JWKS**, enforces issuer/audience/exp/iat/nbf/jti checks and a short lifetime, derives principal identity from verified claims, intersects tenant policy with JWT scopes, and allows only pre-registered P0 workflows. Caller-supplied identity and approval values are rejected in its HTTP envelope. It is **not** an authorization system for P1/P2/P3 writes, and token revocation, IdP key discovery and rate limiting remain operational gaps.

A separate HMAC-linked SQLite gateway-admission journal detects modifications to retained rows with an uncompromised signing key, but **does not detect deleted suffixes, full database rollback or key theft** without independently anchored receipts. Neither this journal nor SQLite is a certified, immutable enterprise audit service.

`Store` and `AuditJournal` connections support ASGI worker threads with local per-connection locks; they do not provide multi-node fencing, distributed transactions, or production SLAs. See [enterprise pilot](enterprise-pilot.md), [runbook](enterprise-runbook.md) and [product milestones](product-milestones.md).


## v0.4.1 additions: admission, audit anchoring and resource limits

- A separate SQLite admission ledger enforces per-tenant and per-principal fixed
  windows transactionally. It stores only SHA-256 digests derived from verified
  claims; these are pseudonymous identifiers, not guaranteed anonymity for
  low-entropy tenant or subject names. It is not network protection, a global distributed limiter or a
  substitute for a reverse proxy WAF/rate limiter.
- Authenticated request ID collisions must return 409 without adapter execution
  or cached outputs. Attempts to reuse another principal's ID remain denied.
- The audit chain's HMAC-authenticated checkpoint must be exported to a *different*
  administrative trust domain. If both the database and the last anchor are
  rolled back, local integrity checking alone cannot detect the rollback.
- `/health/ready` checks local audit integrity but is not a complete identity
  provider, connector, TLS, quota or external-service health check.
- Endpoint execution uses ASGI threadpool; this does not impose provider
  execution deadlines, cancel in-flight I/O or create fenced distributed leases.
- All external mutations remain out of scope for v0.4.1.


### M3.3 verifier replay boundary

A verifier-owned 0600 SQLite challenge ledger supports atomic one-time
acceptance on a single local filesystem. This is not global exactly-once
acceptance, independently anchored audit history, or proof of live provider
execution. Compromised/verifier-copied ledgers can undermine the replay guard;
backup and external security review are required before production. See
[operator protocol](m3-single-use-verifier.md).


### M3.7 reviewer attestation replay boundary

The new verifier-owned SQLite ledger binds one random challenge to one
observation, one source policy and one reviewer **public** key fingerprint.
Transactions suppress concurrent acceptance within the same intact DB; a
reviewer's signature still authenticates an *assertion*, not real provider logs.
Copies/restores of older databases, colluding privileged administrators and
separate verifier instances without shared state can still replay assertions.
Do not treat a successful acceptance as a release or external-write grant.


### M3.8 offline signed ledger checkpoint boundary

An independently pinned Ed25519 signer may certify an exact digest/count
snapshot of one M3.7 verifier ledger. The checker compares this snapshot
against current rows, plus a separately controlled minimum accepted count.
It can detect an older/different restored database only when the current
checkpoint and high-water mark remain protected beyond the verifier host.
There is no automatic checkpoint signing, externally immutable registry,
cross-verifier fencing, or global exactly-once delivery. The status always
remains non-authoritative for production. See
[M3.8 checkpoint procedure](m3-review-external-checkpoints.md).


### M3.10 strict HTTP envelope and readiness boundary (v0.4.12)

HTTP admission requires exactly one `Content-Type: application/json` header,
rejects repeated JSON keys rather than silently trusting the last occurrence,
and rejects malformed or oversized JSON before identity lookup and adapter
dispatch. This reduces inconsistent request interpretation at the application
boundary; a separately managed ingress/proxy still must enforce consistent
HTTP parsing, TLS, body limits and request-header normalization.

`Store.ping()` is synchronized with read/write operations through its per-
connection reentrant lock. Readiness still checks SQLite availability rather
than full file integrity or external provider status; failures return generic
HTTP 503 without secrets. The test suite has deterministic lock-contention
and negative HTTP regression cases, all using local mocks and SQLite.

## M3.11 — GitHub CI evidence cannot authorize a release

A release gate must not interpret a GitHub Actions run's mere existence,
queued state, or an older successful attempt as a verified current commit.
The read-only `ci-premerge` check requires the current PR and `main` SHAs to
match operator expectations and verifies the latest exact-SHA workflow attempt
and its complete Python 3.10/3.12/3.13 job matrix for **both** PR and main.
Missing, failed, queued, truncated, inconsistent or unreachable evidence fails
closed. No write endpoints are used and no API payload/credentials are logged.

This is **advisory CI evidence** only. It does not impose GitHub branch
protection, count code-review approvals, validate the GitHub workflow file
against a separately pinned digest, eliminate TOCTOU, or authorize a merge or
release. Operators must enforce GitHub's protected-branch and reviewer controls
independently, use expected-head-SHA compare-and-swap on merge, and inspect the
resulting `main` CI and audit records.
