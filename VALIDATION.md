# UPAOI MVP v0.3.0 — validation checkpoint

Date: 2026-11-27 (America/Chicago)

## Commands

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m nb_orchestrator.cli demo --db :memory:
PYTHONPATH=src python -m nb_orchestrator.cli agents --db :memory:
python -m compileall -q src
```

## Local execution evidence

- **57/57 unit tests passed** in the source-tree environment (Python 3.13).
- Core DAG demo: `COMPLETED`, three deterministic local steps, 9 events.
- Two-specialist demo: `COMPLETED`, two separate registered workers plus reviewer callbacks, 7 events.
- Existing provider contract and synthetic GitHub/Notion fixture tests remain passing.

### New security regressions

- Principal A cannot replay principal B's completed request by guessing its request ID.
- Denied requests do not alter another run's completed status.
- Two live workers targeting the same unfinished request cannot both execute its adapter against the same SQLite database.
- An abandoned process claim is fail-closed, not automatically stolen.
- Legacy principal-less SQLite request rows cannot be replayed by arbitrary principals.
- Schema validation failures do not log full secret-bearing input payloads.
- Specialist workers cannot expand source references or classification scopes, bypass schema limits, mutate caller payloads, or approve their own result by claiming a reviewer identity.

- GitHub Actions workflow YAML validated using PyYAML, with a regression test guarding the smoke-test step.

## Explicit nonclaims

- Tests use local callbacks and mocked provider responses, not live LLM agents or live provider credentials.
- SQLite-exclusive claims are local to a shared database. They are **not** distributed fencing tokens or safe automatic crash recovery.
- `principal_id` does not authenticate an Internet user; only a trusted host may establish the caller's identity.
- Code is not yet merged into `main`, deployed, or accepted as production ready.
- GitHub-hosted CI for this commit remains unverified until the branch is pushed and the new workflow runs.


## v0.4.0 enterprise read-only gateway — 2026-11-27

- Local Python 3.13.5 editable installation, 86/86 tests, and source compilation passed.
- Initial hosted GitHub CI: [run #46080900625](https://github.com/NeuralBlitz/UPAOI/actions/runs/46080900625) succeeded on Python 3.10, 3.12, 3.13; subsequent documentation commits require their own new head check.
- Added signed RS256 OIDC verification, scoped tenant execution policy, server-defined P0-only workflow catalog, bounded FastAPI endpoint, HMAC-linked audit receipts, audit-verify CLI, concurrency regression tests, fail-closed startup, runbook, product milestone charter, and Dependabot configuration.
- No live identity provider or provider token was provisioned, no external tool writes, and no production deployment, multi-tenant isolation certification, or distributed recovery was performed.
- PR #3 is still subject to review before merge. Source: [Enterprise Pilot](docs/enterprise-pilot.md).


## v0.4.1 internal-alpha admission hardening

- Shared SQLite transaction limits for tenant and verified principal; denies
  are observable as `RUN_RATE_LIMITED` audit events without sensitive IDs.
- Runtime HTTP 429/`Retry-After`, readiness 503 on audit corruption or broken
  admission ledger, and ASGI threadpool execution to avoid event-loop blocking.
- Principal-bound request collision is reported as blocked/HTTP 409, not a 500.
- Audit checkpoint HMAC export and verification against independent stored
  anchors, including truncation/rollback tests.
- These checks use locally generated RSA keys and deterministic mock adapters.
  **No live cloud integration, operational HA, or production approval is implied.**

## M3 read-only identity/provider preflight v0.4.2

- Local suite: **114/114 tests passed** under Python 3.13 after editable install.
- `upaoi preflight --fixture --repo NeuralBlitz/UPAOI --page-id 41325ca4-47c1-81ac-82ae-e167d8fe80fd`: **SIMULATED_ONLY**, no network calls or real identity verification.
- Configured-live preflight verifies a short-lived access token with pinned issuer/audience/JWKS and checks trusted tenant and both read scopes *before* external GETs.
- Provider identities and URLs are verified against operator allowlists. The receipt never returns source text, JWT claims, usernames or credential material.
- Negative-path unit tests cover missing credentials, forged/expired tokens, missing read scope, wrong tenant, source mismatch and sanitized provider exceptions.
- CI includes the offline fixture preflight. **No independently provisioned live IdP/GitHub/Notion credential exercise is claimed**.

## v0.4.3 operational integrity validation (2026-11-27)

- Enterprise startup/readiness/dispatch guard for externally retained HMAC anchors.
- Production-like file placement still requires external operator evidence.
- Path alias and hardlink checks for all three SQLite pilot ledgers.
- HTTP 503 (no tool dispatch) after audit rollback or checkpoint loss.
- Local test run and CI result should be recorded in the release PR before merging.

## v0.4.4 challenge-bound M3.2 evidence (2026-12-01)

- Executable trusted-config source preflight can issue a 300-second HMAC
  process receipt only after signed JWT and bounded source read checks pass.
- New CLI: `preflight-challenge`, `preflight-attest`, `preflight-verify`.
- Negative tests: missing/reused audit key, invalid JWT, forged payload,
  altered challenge, expired evidence, changed tenant/source, synthetic status,
  unexpected extra fields and accidental secret leakage.
- No production networking or actual provider credential was exercised.


### M3.3 — v0.4.5 verifier challenge ledger

- Current local suite: **161 / 161 passed** under Python 3.13 after an
  editable install, including 17 new adversarial verifier tests.
- Atomic `BEGIN IMMEDIATE` guarded single-use acceptance; multi-connection
  race tests and independent CLI process replay tested locally.
- Secret-free, permission-checked SQLite ledger, operator policy binding,
  stale/unknown challenges fail closed, and no consumption on invalid proofs.
- GitHub CI result pending review at time of authoring.
- Tests use synthetic provider fixture readers: **not live M3 verification**.

## v0.4.7 — M3.5 staging provider request-ID correlation

- Baseline v0.4.6: **177** local unittests passing.
- New offline tests for fixed-host GET-only correlation, authorization before
  network access, identity matching, request-ID capture, 403/429/redirects,
  timeouts, MIME/JSON limits and secret redaction.
- Expected local total: **194** tests (including 17 M3.5 tests); check run
  results and GitHub CI separately before declaring integrated.
- This is **synthetic HTTP** testing. No independently provisioned real GitHub,
  Notion or IdP staging credentials have been used. Provider-side logs are not
  included and release approval remains false.


## v0.4.8 — M3.6 independently signed offline review

- Baseline v0.4.7: **194/194** local tests passing.
- New offline reviewer attestation tests cover pinned Ed25519 signature,
  source-policy binding, three required provider records, digest tampering,
  time window, untrusted signer, duplicate JSON keys, private input paths
  and safe CLI redaction.
- New `upaoi preflight-reconcile` CLI consumes private 0600 evidence files;
  no provider networking or signing key is present in the runtime.
- A signature authenticates a *review assertion*, not underlying provider
  log authenticity; all test reviewer signatures and provider entries are
  synthetic. Output always has `release_approved=false`.
- **M3 staging acceptance and production deployment remain unverified.**


## M3.7 — v0.4.9 reviewer assertion one-use acceptance (2026-12-01)

- Local regression suite: **236/236 tests passed** (new 19 M3.7 tests);
  Python 3.13 source-tree validation.
- Verifier-owned SQLite challenge issue and acceptance, separate from M3.3
  process receipt challenge store; binds observation digest, policy digest and
  reviewer public key fingerprint.
- SQLite `BEGIN IMMEDIATE` serializes competing verifier processes; exactly
  one consumer accepts a matching signed assertion. Invalid signatures and
  source-policy mismatches do not consume the challenge.
- Negative tests: stale challenges, forged signatures, source/key rebinding,
  replaced file, hardlink, symlink, unsafe permissions, concurrent consumers,
  independent CLI process replay, and stale signed issuance.
- CI is **pending** until the exact feature commit is hosted on GitHub.
- **No live IdP or provider/admin record exercise** is claimed; independent
  external records and key custody are required before M3 acceptance.


## v0.4.10 — M3.8 external checkpoint protocol (2026-12-02)

- Local Python 3.13.5 regression suite: **248/248 passed** (236 baseline + 12
  new M3.8 offline tests) on a clean editable installation, with legacy
  SQLite connection ResourceWarnings still present in older tests.
- New test cases verify exact signed snapshot, signer/public-key pinning,
  monotone accepted floor, content tamper, missing/corrupt/unsafe ledger,
  future/expired checkpoint and CLI redaction, plus simulated rollback to an
  older but still correctly signed state.
- Security nonclaim: if floor remains stale, that older signed state **can
  still verify**. Cross-host replay protection and independent checkpoint
  retention cannot be proven by a local unit test.
- No live IdP or provider access, external notary, secret custody, or
  production deployment was exercised. GitHub CI must be verified separately
  on the exact branch and merged commit.


## M3.9 — v0.4.11 enterprise resource cleanup candidate

- Base source: PR #20 v0.4.10 (248 baseline unit tests); this change is stacked
  on PR #20 while its hosted Actions matrix remains queued. Do not merge the
  dependent PR before resolving the base CI/merge gate.
- LIFO factory ownership stack closes managed OIDC public keyset, HMAC audit
  journal, SQLite admission quota and execution store on **every tested failure
  path** and ASGI lifespan shutdown.
- Historical `test_enterprise_gateway.py` leaked three SQLite handles because
  it did not enter `TestClient` lifespan. Rewritten to use a context manager;
  standalone 36-test enterprise gateway suite completes without ResourceWarning
  when run under Python 3.13 with tracemalloc and warnings enabled.
- New lifecycle tests cover successful app shutdown, engine/HTTP/quota creation
  failures, static JWKS compatibility, store context management and exceptional
  scope exit. Assertions are independent of real GitHub/Notion traffic.
- HTTP app version is loaded from installed distribution metadata (not stale
  hard-coded 0.4.6). Full test/CI results must be checked separately.
- This resolves identified local connection leaks; it does **not** establish
  leak freedom of the complete product, HA failover, or production acceptance.


## M3.10 — v0.4.12 strict HTTP parsing and readiness serialization

- v0.4.11 source baseline: **255/255 local tests** and an exact-file-equivalent
  GitHub merge of PRs #21 then #20. Main commit:
  `64372475402f263ef5b2a7539ce926e18d3941a0`.
- Ten new offline regression tests for duplicate JSON member names, repeated
  HTTP `Content-Type`, successful canonical admission, pre-dispatch 400/413,
  synchronized store health probes, failed closed-store readiness and generic
  HTTP 503. No real identity provider or external adapter was contacted.
- **Hosted CI is pending until the exact new branch is pushed and tested.**
- This hardening neither proves reverse-proxy safety nor approves production.


## M3.11 — v0.4.13 exact-SHA hosted CI evidence gate

- Read-only `ci-premerge` checks exact pull-request head and `main` base SHAs,
  refuses drafts/nonmergeable or cross-repo heads, and checks the latest `Test UPAOI`
  workflow run for the exact PR and current main commits.
- Requires all three expected Python-version job names to be completed and
  successful for both selected runs; queued, stale, failed, missing or incomplete
  records cause HOLD. It never merges or approves production release.
- New offline tests use mock GitHub API documents; no real IdP or provider tokens
  required. Live GitHub API availability must be verified separately and its
  result is not a substitute for protected branch rules.
