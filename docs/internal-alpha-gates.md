# Internal alpha admission and audit acceptance gates — UPAOI v0.4.1

**Status:** implemented locally and verified by automated tests; not deployed.
**Product use case:** authorized read-only portfolio intelligence across an
explicitly allowlisted GitHub repository and Notion page. A manifest is a
reference packet, not an independently verified factual research report.

## Implemented contracts

1. **Verified identity:** RS256 issuer/audience/tenant validation with public
   signing keys pinned by the operator; no auto-downloaded JWKs and no
   untrusted algorithm selection.
2. **Capability gate:** tenant-policy workflow/capability/scope intersections;
   P1/P2/P3 provider actions rejected.
3. **Admission quota:** uniform per-tenant and per-principal fixed-window
   counters in a third durable SQLite file, as an internal-alpha concurrency
   control. 429 with bounded `Retry-After`; no capability dispatch on denial.
4. **Transport:** bounded JSON request body, one bearer header, generic 401/403,
   409 for request collision, 429 for quota, and HMAC-audited outcomes.
5. **Audit:** HMAC-chained local append-only-by-application audit journal; local
   corruption detection, signed checkpoint export and verification against an
   **independently retained** checkpoint. Not immutable or independently anchored
   until an operator protects a copy elsewhere.
6. **Readiness:** 503 when local audit/SQLite checks fail. Does **not** verify
   external provider health or end-to-end credentials.

## Pending operational evidence — internal alpha NO-GO

- [ ] Confirm actual OIDC issuer/JWKS/claims/scopes in a segregated test tenant;
      validate signing-key rotation and revocation with a real IdP.
- [ ] Configure separate read-only GitHub and Notion credentials in a vault;
      prove the allowlisted source workflow end to end against provider APIs.
- [ ] Prove tenant isolation under deliberately swapped credentials and policy
      changes, with independent reviewer signoff.
- [ ] Configure TLS ingress, distributed denial-of-service controls, egress
      allowlist, logging redaction and bounded API timeouts; test deployments.
- [ ] Retain signed audit anchors in an external append-only destination under
      separate administrator rights and drill detection of truncation/rollback.
- [ ] Run data retention/privacy assessment and documented cleanup/restore.
- [ ] Run signed dependency inventory/SBOM and SCA; triage vulnerabilities.
- [ ] Perform penetration test and disaster/incident exercise, with named owner
      for the release decision.

## Product milestones

- **M2.1 implemented locally:** internal-alpha safety gates, request budgets,
  provider-response transport isolation, audit checkpoints and CI verification.
- **M3 pending:** authorized cloud IdP+provider integration, audit anchoring and
  operating playbooks tested against an actual deployment.
- **M4 pending:** durable PostgreSQL event journal, fenced work leases, provider
  receipt/effect reconciliation, telemetry and security evaluation.
- **M5 pending:** operator dashboard, customer pilot research, approvals and UX.

**Do not enable external writes, merge to main, or deploy** based only on the
automated success of this patch.

## v0.4.3 operational integrity layer

- [x] Optional externally retained signed audit anchor is enforced on startup, readiness and admission (automated unit tests).
- [x] Local SQLite path configuration rejects relative and physical aliases.
- [x] Audit rollback blocks HTTP execution with generic 503 and no adapter call.
- [ ] Validate the checkpoint is actually retained in a separately administered immutable store.
- [ ] Prove anchoring cadence, audit key rotation and restore drills in a real deployed environment.

## v0.4.6 managed IdP public-key rotation (M3.4)

- [x] Local, operator-managed RS256 JWKS keyset: monotone CAS epochs, kid
  continuity, deliberate revocation, and per-request reload (offline tests).
- [x] Optional gateway factory integration, database alias checks and shutdown
  cleanup for owned runtime stores.
- [ ] Independently verify key rotation/revocation with a live IdP, vault-managed
  credentials, external epoch/digest anchor and provider-side logs.

See [M3.4 rotation procedures](m3-jwks-rotation.md). The local change does not
complete production identity or M3 staging acceptance.

## v0.4.7 — M3.5 provider request correlation

- [x] Capture bounded provider response request IDs from fixed GitHub/Notion
  read-only endpoints only after valid JWT+tenant+scope admission (offline
  tests); fail closed on unexpected IDs/status/response content.
- [x] CLI output excludes source content, raw response JSON and credentials;
  it explicitly marks independent provider-log reconciliation as pending.
- [ ] Exercise the command with real provider tokens in a restricted staging
  network. Independently verify each request ID in provider-side records,
  tenant permissions, and IdP test session logs.
- [ ] Archive protected evidence and obtain independent operator sign-off.

See [M3.5 procedures](m3-provider-correlation.md). **M3 remains NO-GO.**


## v0.4.8 — M3.6 signed independent reviewer assertions

- [x] Offline verifier for a separately managed Ed25519 reviewer public key,
  fresh challenge and exact three-record GitHub/Notion request correlation
  (synthetic regression tests only).
- [x] Operator source-policy digest binding, controlled JSON input,
  duplicate-key and symlink denial, generic failures and safe redacted output.
- [ ] Obtain genuine admin/support records under independent access control,
  archive each source entry, and sign the review on a distinct operator host.
- [ ] Establish reviewer-key custody/rotation, replay registry, and independent
  review of the underlying provider records and IdP access trail.
- [ ] Complete all real live IdP and provider security acceptance gates under
  [Issue #4](https://github.com/NeuralBlitz/UPAOI/issues/4).

A signed review assertion is **not independently authenticated provider
logging** and does not authorize production or release. See
[the M3.6 review runbook](m3-independent-review.md).


## v0.4.9 — M3.7 one-time signed reviewer assertion verification

- [x] Issue challenge in a verifier-owned 0600 SQLite database, bound to a
  specific observed request-ID set, source policy and pinned reviewer public key.
- [x] Atomically consume only after complete M3.6 Ed25519 signature and
  policy verification, including process-safe concurrent replay tests.
- [x] Reject expired/unknown challenges, altered observation or reviewer key,
  unsafe database paths, duplicates and invalid signatures; no release approval.
- [ ] Independently retain challenge-acceptance history outside the verifier
  host; prove no cross-verifier / restored-ledger replay or global consensus.
- [ ] Exercise actual IdP + read-only GitHub/Notion staging requests, original
  provider log review, key rotation and security approval.

See [M3.7 runbook](m3-review-one-time.md). **M3 remains NO-GO**.


## v0.4.10 — M3.8 offline independent checkpoint comparison

- [x] Deterministically snapshot all M3.7 issued/consumed challenge rows inside
  one SQLite read transaction; return SHA-256 and counts without raw IDs.
- [x] Check separately signed Ed25519 checkpoint against pinned signer key,
  ledger label, one-hour expiry and independently protected accepted-count floor.
- [x] Reject mismatched current DB state, signed payload tampering, missing
  checkpoint, bad file permissions or invalid counter; never approve releases.
- [ ] Actual signer custody, independent high-water retention, automatic notarization
  and recovery drills, cross-host authoritative consensus, original provider
  evidence and live IdP/Notion/GitHub staging exercise.

[Read M3.8 security runbook](m3-review-external-checkpoints.md). **NO-GO.**


## M3.9 — lifecycle integration gate (v0.4.11)

- [x] Local factory construction failures release already acquired SQLite
  execution/audit/quota and managed public-keyset handles via `ExitStack`.
- [x] Successful ASGI lifespan shutdown releases those four handles.
- [x] Fixed the existing HTTP test that omitted lifespan entry; added
  regression tests for constructor and shutdown paths.
- [ ] Hosted GitHub Actions CI on this feature commit and post-merge `main`.
- [ ] Real operator staging server shutdown/restart and credential-rotation
  exercise; independent monitoring/DB connection audit.
- [ ] Original provider log and tenant-isolation acceptance, external security
  review and release sign-off.

M3 remains NO-GO for production. M3.8 / PR #20 is a prerequisite branch.


## M3.10 — HTTP contract and SQLite readiness hardening (v0.4.12)

- Exactly one JSON `Content-Type` header per run request; reject duplicated
  headers or repeated JSON object field names before bearer verification,
  quota allocation, audit writes or provider dispatch.
- The execution-store readiness probe is synchronized with the worker
  lock, and a closed/unavailable SQLite connection yields a sanitized 503.
- Unit tests for ambiguous requests, oversized bodies, closed stores and
  deterministic read/write lock contention. No network requests are made.
- This change requires exact PR and `main` hosted CI before it can be called
  integrated or hosted-verified. Local unit tests alone do not meet M3.
- External IdP staging, real provider-side log reconciliation, independent
  checkpoint custody and third-party security review remain pending.


## M3.11 — CI evidence before source integration

- [x] Read-only exact-SHA PR/`main` CI evidence check with fail-closed pending,
  failed, missing and malformed GitHub run/job metadata.
- [x] Tests prevent older success from hiding a newer queued run.
- [ ] Actual GitHub branch protection/required-review enforcement verified.
- [ ] Post-merge CI on the final merge commit completed successfully.
- [ ] External IdP, provider logs, protected audit custody and security signoff.

A green CI-evidence report is **not** approval to merge, deploy, or close M3.
