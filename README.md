# NeuralBlitz UPAOI — governed agent orchestration Enterprise Pilot Candidate v0.4.13

[![Test UPAOI](https://github.com/NeuralBlitz/UPAOI/actions/workflows/ci.yml/badge.svg)](https://github.com/NeuralBlitz/UPAOI/actions/workflows/ci.yml)

**UPAOI (Universal Plugin and Agent Orchestration Intelligence)** is a local, permission-aware Python workflow engine for constructing bounded, inspectable multi-agent flows. It currently supports deterministic local specialist handlers and strictly read-only GitHub/Notion REST adapter contracts.

**Status: enterprise read-only pilot candidate / NOT production-ready.** This is **not** a hosted autonomous agent platform, does **not** automatically inherit connected ChatGPT plugins, and does **not** dispatch to real LLM workers by default.

- [Canonical architecture blueprint](https://app.notion.com/p/41325ca447c181ac82aee167d8fe80fd)
- [GitHub repository](https://github.com/NeuralBlitz/UPAOI)
- [Integration limitations](docs/integration-plan.md)
- [Security and trust boundaries](docs/security.md)
- [Agent handoff contract](docs/agent-handoffs.md)

## v0.4 enterprise gateway (new, opt-in)

The optional REST gateway adds server-verified RS256 access tokens against operator-pinned public JWKS; tenant/workflow/capability/scope ACLs; authenticated namespaced request IDs; a strict read-only, server-registered workflow catalog; bounded JSON request envelopes; and HMAC-linked gateway audit receipts. It is **not deployed** and it does **not** inherit ChatGPT plugin credentials or enable autonomous external writes.

- [Enterprise gateway threat boundaries and setup](docs/enterprise-pilot.md)
- [Enterprise product milestone charter](docs/product-milestones.md)
- [Operator runbook and launch gates](docs/enterprise-runbook.md)
- [OIDC and service bootstrap module](src/nb_orchestrator/enterprise_app.py)

All live HTTP execution requires external IdP/public-key configuration, tenant/source allowlists, separate persistent state and audit stores, and separately provisioned GitHub and Notion credentials. Without these it refuses to start. **No live identity or provider end-to-end validation has been performed.**

## Implemented capabilities

- Version-pinned capability registry, risk classification, scopes, health checks and deterministic matching.
- Explicit agent capability allowlists intersected with per-workflow grants; unknown tools are denied by default.
- Dependency-validated DAG execution and structured references to completed step outputs (no `eval`).
- JSON Schema validation at input/output boundaries; errors sanitized before audit logging.
- SQLite checkpoints and event history, request/spec digest reuse, and quarantine of unfinished consequential operations.
- **v0.3:** Request IDs bound to a specified principal; completed results cannot be replayed under another principal, even if the caller knows their request ID.
- **v0.3:** Atomic SQLite execution claims prevent two local workers from invoking the same unfinished request at once. Claims have **no automatic expiration**: a process crash may require trusted operator investigation before replay.
- **v0.3:** Bounded, JSON-only specialist handoff packets with explicit objective, source references, data classification, acceptance criteria, immutable worker contracts and a separately registered reviewer.
- **v0.3:** Executable two-specialist local workflow (`analyst -> auditor`) with provenance and reviewer decisions. These workers are deterministic host callbacks, **not autonomous LLM agents**.
- Read-only, explicit allowlisted GitHub repository and Notion page REST adapters with scoped operator-provided credentials (not ChatGPT plugin credentials).
- CI test matrix covering Python 3.10, 3.12 and 3.13.

## Install and test

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[ci,enterprise-test]"
python -m unittest discover -s tests -v
upaoi demo --db ./sandbox.sqlite
upaoi agents --db ./agents.sqlite --principal-id local-operator
upaoi health --inventory data/plugin-health-2026-11-22.json
```

`--principal-id` is a local **label**, not authentication. A future trusted gateway must derive principal identity from verified sessions, never from an untrusted request field.

Run a reproducible **synthetic** GitHub/Notion fixture without live network access:

```bash
upaoi sources --fixture \
  --repo NeuralBlitz/UPAOI \
  --page-id 41325ca4-47c1-81ac-82ae-e167d8fe80fd \
  --db fixture.sqlite --request-id fixture-001
```

For separately provisioned read-only provider credentials, see `.env.example` and [the integration plan](docs/integration-plan.md). These integrations are **not** automatically authenticated by the connected ChatGPT GitHub or Notion applications.

## Agent handoffs

A trusted host registers an explicit specialist contract (agent ID, version, input/output schema, permitted source references and size quotas), a callable handler and a separate reviewer. The caller must supply a permitted specialist, permitted source references and permitted data classification. A valid source document **cannot grant itself new tools**, and a reviewer's acceptance **cannot authorize a write operation**.

Use `upaoi agents` to exercise the two-step pipeline and inspect accepted outputs. See [docs/agent-handoffs.md](docs/agent-handoffs.md) for the full contract and sample usage.

## Safety boundaries and limitations

- `P0` read operations have explicit grants and scope checks. `P1/P2/P3` operations additionally require approval IDs, idempotency and a trusted verifier, but these inputs are **not cryptographic approval receipts**. **Do not expose such operations in a public API.**
- `principal_id` is a trusted host assertion in the Python API, not an authentication system. A public web service must derive it from verified identity and enforce tenant isolation at all resource boundaries.
- Exclusive SQLite claims prevent concurrent attempts in the same shared database. They are not distributed fencing tokens or a queue; an abandoned claim is **not** automatically reset or stolen.
- Legacy pre-v0.3 request rows without a principal remain inaccessible until an operator performs a deliberate, audited migration; new databases are preferred for local demos.
- SQLite state is not encrypted, cryptographically immutable, or multi-tenant hardened. Treat local DB files as sensitive.
- Reviewers in the demo validate deterministic output contracts, not external factual truth or source credibility.
- No real specialist-model dispatch, durable queue, secure approvals, external-action outbox, multi-tenant RBAC, credential vault, hosted runtime, telemetry service, or production deployment exists yet.

## Development workflow

`main` includes the merged v0.3 security and agent-handoff implementation ([PR #2](https://github.com/NeuralBlitz/UPAOI/pull/2)). The enterprise v0.4 gateway and M3.1–M3.8 code controls are integrated into `main`, but are not deployed or certified. Improvements are proposed on new branches and verified through CI before merging. Do not merge into `main` or deploy production changes without explicit authorization.

## Repository layout

- `src/nb_orchestrator/engine.py`, `store.py`: policy, execution, principals, exclusive claims, checkpoints.
- `src/nb_orchestrator/agent_runtime.py`: bounded specialist contracts and dispatch.
- `src/nb_orchestrator/agent_workflow.py`: two-specialist local demonstration.
- `src/nb_orchestrator/providers.py`: read-only GitHub/Notion provider adapters.
- `tests/`: regression and security tests.
- `docs/`: architecture, integration, agent and security documentation.


## Enterprise admission and externally anchored auditing (v0.4.1)

The opt-in enterprise gateway includes **fixed-window quotas enforced inside SQLite
transactions** for both the verified tenant and verified principal. A denied
request returns HTTP 429 with a bounded `Retry-After`, without invoking the
workflow. Every attempt, including a cached replay, consumes admission budget.
This protects internal-alpha execution capacity; it is **not** DDoS protection.
Use independent TLS ingress rate limits and a shared multi-node quota service
before a production launch.

For the environment-configured gateway, `UPAOI_ADMISSION_DB` is **required**
and must point to a distinct durable SQLite file. This intentional internal-alpha
configuration gate fails startup if the admission ledger is omitted.
Limits default to `UPAOI_TENANT_REQUESTS_PER_MIN=100` and
`UPAOI_PRINCIPAL_REQUESTS_PER_MIN=25`. These defaults must be benchmarked;
invalid settings fail startup. The app stores only hashed principal/tenant IDs
in the quota database.

`GET /health/ready` verifies the audit chain and local execution/admission
connections and returns 503 on failure; `/health/live` remains a minimal process
liveness endpoint. The asynchronous HTTP route delegates blocking execution to
a thread pool to keep the ASGI event loop responsive.

To export a signed checkpoint for an **independent, access-controlled store**:

```bash
UPAOI_AUDIT_KEY_HEX=... upaoi audit-anchor --audit-db /var/lib/upaoi/gateway-audit.db > anchor.json
UPAOI_AUDIT_KEY_HEX=... upaoi audit-verify --audit-db /var/lib/upaoi/gateway-audit.db --anchor-file anchor.json
```

The anchor is only useful against rollback when retained outside the host,
backed by an independently controlled retention policy, and protected from the
signing-key holder. See `docs/internal-alpha-gates.md`. No cloud anchor, IdP
registration or live external connector smoke test is included in this build.


## M3 read-only identity/provider preflight (v0.4.3)

A synthetic smoke test is safe to run without any credentials:

```bash
upaoi preflight --fixture --repo NeuralBlitz/UPAOI --page-id 41325ca4-47c1-81ac-82ae-e167d8fe80fd
```

This returns `SIMULATED_ONLY` and **must not** be described as a live provider
success. For a deliberately configured real smoke test, an operator must supply
`UPAOI_OIDC_ISSUER`, `UPAOI_OIDC_AUDIENCE`, `UPAOI_OIDC_JWKS_JSON`,
`UPAOI_TENANT_ID`, `UPAOI_OIDC_TEST_ACCESS_TOKEN`, `UPAOI_ALLOWED_REPO`,
`UPAOI_ALLOWED_NOTION_PAGE`, `UPAOI_GITHUB_TOKEN` and `UPAOI_NOTION_TOKEN`
through a protected runtime secret manager. Then run `upaoi preflight` without
CLI-supplied resource flags. It verifies the bearer token against operator-pinned
JWKS, enforces tenant and two read scopes, and performs only allowlisted GET
operations. The receipt intentionally omits source text, token claims, API
responses and credential material. It is **not** a penetration test or an
enterprise product release certificate. See `docs/m3-preflight.md`.

## M3.1 Operational-integrity improvements (v0.4.3)

The opt-in pilot can require an operator-retained HMAC audit checkpoint at
startup and before each read-only request. A missing or forged anchor, or
rollback of previously anchored events, fails closed (HTTP 503) without provider
execution. The enterprise factory additionally rejects physically aliased
SQLite execution/audit/quota database paths. See
[operational integrity](docs/operational-integrity.md) for limitations and tests.

**Neither code-level enforcement nor an on-host file establishes independent
audit retention.** Real operator-managed storage, credential lifecycle, live
provider verification and production threat-model review remain outstanding.

## M3.2 operator-challenged preflight receipts (v0.4.5)

The optional, strictly read-only `upaoi preflight-attest` requires separate
protected JWT, GitHub and Notion credentials and a distinct evidence HMAC key.
An independent operator first generates a 256-bit challenge with
`upaoi preflight-challenge`, then supplies it with `--challenge`. The output
is a short-lived (maximum five-minute) process-signed receipt, with no token,
subject, source content or repository/page excerpt. The operator verifies a
receipt using `upaoi preflight-verify --challenge <hex> --evidence-file /safe/receipt.json`
and pinned source/tenant/issuer configuration. Offline synthetic fixtures **cannot**
be passed through this CLI evidence path.

**This is not independent proof that real provider calls occurred.** A trusted
reviewer must separately inspect approved provider-side access logs and IdP
telemetry. This preflight does not grant release approval or write authority.
See [M3.2 attestation runbook](docs/m3-attestations.md).


## v0.4.5 — M3.3 verifier-owned single-use evidence (offline)

Challenge-bound M3.2 receipts now support **durable single-use acceptance**
through a **separate operator-owned SQLite verifier ledger**. Issue with
`upaoi preflight-issue --challenge-db /private/verifier/challenges.sqlite` and
verify with `upaoi preflight-verify-once --challenge-db ... --challenge ... --evidence-file /private/receipt.json`.
A receipt can be accepted only once per ledger, under serializing SQLite
transactions. The old `preflight-verify` is stateless and *not* replay-safe.
See [single-use operator protocol](docs/m3-single-use-verifier.md). This is
local/offline code — no live provider integration, production write permission,
or third-party proof of external calls has been established.

## M3.4 operator-pinned signing-key rotation (v0.4.6)

Opt-in `UPAOI_OIDC_KEYSET_DB` loads a strict, operator-provisioned, versioned
SQLite public JWKS store. Key rollover is monotonic and compare-and-swap
controlled; retired keys stop authenticating on later requests. Static JWKS
configuration remains available when no store is configured. The public HTTP
API **cannot** rotate keys, and the gateway does not discover or trust remote
JWKS automatically. See [M3.4 operator procedures](docs/m3-jwks-rotation.md).

**Important:** tests are offline with synthetic RSA keys, not real IdP
rotation or an enterprise production signoff. Current canonical source includes v0.4.6. Any later changes remain
subject to CI and PR review.

## M3.5 read-only provider request correlation (v0.4.7)

`upaoi preflight-correlate` is a separate opt-in **staging** command that uses
pinned OIDC identity and independently provisioned GitHub/Notion read-only
credentials. Its fixed-host GET transport captures each provider's opaque
request ID for a later independent log review, without emitting token claims,
source content or bearer credentials. Missing provider response IDs, 403/429,
redirects, invalid source identities or non-JSON results fail closed.

The output is always marked `PENDING_INDEPENDENT_PROVIDER_LOG_CORRELATION`.
**It is not itself independent evidence that real APIs were reached**, and is
not an authorization to deploy. The 194-test local regression suite is
simulated, not an actual credentialed provider run. See
[M3.5 provider request-correlation runbook](docs/m3-provider-correlation.md).


## M3.6 — independent reviewer assertion verification (v0.4.8)

`upaoi preflight-reconcile --observation-file <private-file> --review-file <private-file>`
verifies a separately signed Ed25519 reviewer assertion for exactly three
GitHub/Notion read-only request IDs. The verifier pins a public key, a
64-hex reviewer challenge, and the operator-approved source-policy digest.
It enforces strict timestamps, source operations, GET/200 matches, bounded
private evidence JSON, schema integrity and domain-separated signatures.

This is an **offline verification of a reviewer assertion**, not direct
verification of provider logs. The reviewer and original records must be
independently administered. It never signs reports, accesses provider APIs,
grants capabilities or approves production release. See
[the M3.6 independent review protocol](docs/m3-independent-review.md).
**M3 stays NO-GO** until actual IdP/provider staging exercise and separate
security approval are completed.


## M3.7 — one-time independently signed reviewer acceptance (v0.4.9)

The optional offline verifier now offers a *separate* operator-owned SQLite
review challenge ledger. `upaoi preflight-review-issue` binds a fresh 256-bit
challenge to the exact M3.5 observation, pinned policy and reviewer public key.
`upaoi preflight-review-verify-once` atomically accepts the corresponding
Ed25519-signed M3.6 assertion **at most once per intact ledger**. Invalid
signatures do not consume challenges. Reused, expired, mismatched or replaced
ledgers fail closed. See [M3.7 one-use runbook](docs/m3-review-one-time.md).

**Not provider-log proof:** a successful one-use verification authenticates a
reviewer assertion, not provider record authenticity, live staging coverage,
security signoff or deployment approval. The older stateless
`preflight-reconcile` remains available and is *not* replay safe.


## M3.8 — externally signed verifier-ledger checkpoints (v0.4.10)

The offline operator command `upaoi preflight-review-ledger-snapshot` streams
all issued/accepted M3.7 challenge rows into a deterministic SHA-256 state digest.
A separately controlled Ed25519 signer may sign that snapshot;
`upaoi preflight-review-checkpoint-verify` then compares the *exact* live
ledger state and its accepted-count high-water mark against the pinned signed
statement. No raw challenges or source content appear in output.

This detects a ledger restore that differs from the **current retained
checkpoint**, provided the signer and the independently pinned minimum accepted
count are not rolled back together. It cannot prove independent retention or
stop replay on cloned hosts, and it does not automatically notarize each
acceptance. See [M3.8 recovery and external checkpoint runbook](docs/m3-review-external-checkpoints.md). Live M3 and production remain NO-GO.

### M3.9 — Enterprise pilot resource ownership (v0.4.11)

The environment-configured HTTP application owns the read-only SQLite
execution, audit, quota, and (when configured) managed public-keyset handles as
one startup unit. The factory uses a LIFO cleanup stack to close previously
acquired resources **on any construction exception**, including engine or HTTP
app initialization failure. On successful startup, the ASGI lifespan shutdown
owns that same stack and closes all handles. Test clients **must** use a
context-managed lifespan (`with TestClient(app)`) to exercise resource cleanup.

`Store` also supports explicit `close()` and Python context-manager usage.
The HTTP app version is derived from installed package metadata instead of the
former fixed `0.4.6` string. Six new cleanup/ownership tests and an exception-
path test are included. This is **local service lifecycle hardening**, not
provider credential verification, distributed availability, or a production
readiness claim. M3 Issue #4 remains open. For pending v0.4.10 source integration,
see PR #20; v0.4.11 is layered on top of that branch.


### M3.10 — Strict HTTP admission and synchronized readiness (v0.4.12)

The opt-in read-only gateway rejects ambiguous incoming `Content-Type` headers
and duplicate JSON member names in `POST /v1/runs` before authentication,
admission-budget accounting, audit submission, or adapter dispatch. The
execution SQLite readiness probe now runs under the same `Store` lock used by
worker methods, preventing cross-thread use of the shared connection without
serialization. A closed or unusable Store fails readiness with HTTP 503.

These are **local contract protections**, not reverse-proxy request-smuggling
certification, proof of secure TLS ingress, or live provider staging evidence.
External P1–P3 writes and production release remain disabled under M3 Issue #4.

## M3.11: exact-SHA hosted CI evidence gate (v0.4.13)

The new **read-only** `upaoi ci-premerge` command cross-checks GitHub's current
PR and `main` SHA, the latest exact-SHA hosted workflow runs, and **all three**
Python 3.10/3.12/3.13 job conclusions. It fails with a nonzero exit on
queued/failed/missing/incomplete CI evidence, including when an older run passed
but a newer one is queued. This is **not automatic merge approval** and does
not override independent security review or branch protections.

See [M3.11 CI evidence gate](docs/m3-ci-evidence-gate.md) for the exact CLI
contract, credential rules, and concurrency limitations.
