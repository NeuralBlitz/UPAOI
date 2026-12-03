# UPAOI Enterprise Pilot — Operator Runbook (preproduction draft)

## Preconditions (not currently verified)

- A trusted identity provider issues RS256 JWT access tokens with validated issuer, fixed API audience, `sub`, `tenant_id`, `scope`, `jti`, and bounded `exp`/`iat`/`nbf`.
- Public JWKS is injected from a trusted deployment pipeline; private keys never enter application configuration. Document and test rollover.
- Dedicated scoped GitHub and Notion credentials are provisioned through a secrets manager; the ChatGPT-connected apps do not supply credentials to this Python process.
- A trusted HTTPS ingress enforces TLS, rate limits, request isolation, request limits and authenticated operator-only admin access.
- Dedicated persistent databases exist with filesystem ACLs, encryption-at-rest, backup/restore and audit-chain external anchoring. The current SQLite layer is not HA storage.

## Installation & local verification

```bash
python -m pip install -e '.[ci,enterprise-test]'
python -m unittest discover -s tests -v
python -m nb_orchestrator.cli agents --db :memory:
```

## Local test service

Follow [Enterprise pilot configuration](enterprise-pilot.md) and supply the required environment variables through a protected source. Run only on loopback for manual tests:

```bash
python -m uvicorn nb_orchestrator.enterprise_app:build_app_from_environment --factory --host 127.0.0.1 --port 8000
```

Only `/health/live` is unauthenticated. It says nothing about IdP readiness, database/credential health or actual workload readiness. Do **not** expose the sample app on `0.0.0.0` or publish it as enterprise-ready.

## Before any production candidacy

- Prove malformed/expired/wrong-issuer/wrong-audience/tampered JWTs are denied.
- Prove access control to the *exact GitHub repository and Notion page* using real provider credentials and read-back.
- Prove tenant-bound request IDs, scope revocation on replay, and denied high-risk capabilities.
- Confirm separate least-privilege identities for operators, services and agents.
- Stress-test SQLite contention before replacing it with a production-grade event store and fenced lease scheduler.
- Verify independent audit receipt storage, external chain anchoring, provider request traces and retention policy.
- Exercise restore-to-clean-environment, credential revocation, outage replay/quarantine, failed-provider fallback and rollback.
- Run an external security assessment and close critical/high vulnerabilities before enabling writes or inviting customers.

## Incident response basics

- **Suspected credential compromise:** revoke the upstream token/key, block ingress, preserve logs off-box, rotate secrets through change control; do not copy credentials into tickets or agent context.
- **Unexpected duplicate action:** disable any write-capable connector, quarantine the logical effect ID, inspect provider evidence and reconcile before retry. Writes are disabled in the v0.4 pilot.
- **Audit HMAC mismatch:** stop admission immediately, preserve database and signing key material separately, investigate, compare with independent anchors and backups. Never silently reset the log.
- **Stuck execution:** do not clear SQLite `claim_token` while the original worker might be running. Quiesce the old worker and follow an operator reconciliation procedure.
- **IdP outage / key rotation:** fail closed for admission. A liveness 200 is not operational readiness. Rotate public keys through reviewed configuration changes, not by trusting a JWT's `jku` header.

## Release evidence template

Record source commit/PR, CI run IDs and conclusions, dependency/scan results, observed load profile, IdP acceptance test records, tenant ACL results, signed approval for any high-risk action, audit-anchor verification, backup/restore drill results, known gaps and rollback instructions. Retain in the canonical Notion implementation ledger.

## Inspect existing audit receipts (offline)

Supply the same protected HMAC signing key used at event time and run:

```bash
python -m nb_orchestrator.cli audit-verify --audit-db /secure/path/gateway-audit.sqlite
```

The command rejects missing files or corrupted historic rows and prints the validated count and MAC tip. Back up and independently anchor that tip and sequence in a separate trust domain. **An unanchored deleted suffix cannot be detected by the local-only check.**


## v0.4.1 admission-ledger upgrade checklist

Before starting the environment factory, configure a **third distinct durable**
SQLite file with `UPAOI_ADMISSION_DB=/var/lib/upaoi/admission.sqlite`.
The variable is mandatory for this pilot; if unset or if it aliases the
execution/audit database, startup intentionally fails closed. Back up this
ledger and restrict its filesystem permissions under the service identity.

Optional policy ceilings are `UPAOI_TENANT_REQUESTS_PER_MIN=100` and
`UPAOI_PRINCIPAL_REQUESTS_PER_MIN=25`; a tenant limit must be at least the
principal limit. These values are prototype defaults, not production SLAs.
A 429 response includes a short `Retry-After`. A 409 is a request-ID collision or
a blocked execution and must not trigger an automatic write retry.

Use `upaoi audit-anchor --audit-db ...` to export a signed checkpoint and
**retain it externally**, away from the application host and audit key holder.
Use `upaoi audit-verify --audit-db ... --anchor-file ...` to detect deletion or
rollback of records predating that checkpoint. Do not claim the host is
independently anchored until that external storage and verification have
actually been configured and tested.

For ingress readiness, `GET /health/ready` tests local integrity and SQLite
health only. Continue to use the original runbook for TLS, secret management,
egress policy and independent IdP/provider integration smoke tests.


## M3.9 — ASGI and SQLite lifecycle safety

The v0.4.11 environment factory acquires managed JWKS public keyset, admission
journal, quota store, and execution store with a single exception-safe ownership
stack. Configuration/engine construction failure closes resources already
acquired, including the managed keyset. Normal shutdown happens through the
ASGI lifespan. A server that never starts or never runs lifespan is not an
accepted deployment configuration. Do **not** call the factory repeatedly
without starting/closing each returned app.

Checks: issue synthetic JWTs only in tests, confirm read-only `/health/ready`,
exit the TestClient lifespan, and verify explicit closure of all four handles.
The gateway has no authority to run provider writes or production deployment.
No provider login, independent network attestation, TLS ingress or secret vault
has been verified by these lifecycle tests. Keep M3 admission **NO-GO** until
real staging and independent security review are completed.


## M3.10 — HTTP admission / readiness negative checks (v0.4.12)

On an isolated internal staging node, verify that the gateway rejects
ambiguous duplicate `Content-Type` headers and JSON objects with repeated
`workflow_key` or `request_id` fields with HTTP 400, **before** a provider
call or quota consumption. `POST /v1/runs` still accepts one canonical
JSON body with one authorization bearer token. Use a trusted ingress to reject
ambiguous headers before they reach the application and to enforce TLS/egress
policies. This application-level parser alone does **not** settle all HTTP
request-smuggling or intermediary interpretation risks.

During concurrent worker activity, `/health/ready` now probes the shared
SQLite execution Store under its own RLock. A closed or broken database must
produce sanitized HTTP 503. Treat liveness as process-only; readiness does not
validate the hosted IdP or external GitHub/Notion APIs. Keep the M3 staging
release gate open until those external checks are independently exercised.

## M3.11 — Pre-merge hosted CI check

Before integrating a PR, run `upaoi ci-premerge --pr-number N --expected-head
<FULL_40_HEX_SHA> --expected-main <FULL_40_HEX_MAIN_SHA>` from an authenticated
operator workstation. This tool does **not** change GitHub state. A nonzero
exit/`HOLD` is a mandatory stop; the diagnostic reason is deliberately generic.
Even `CI_EVIDENCE_VERIFIED` is only a confirmation of hosted test metadata,
not approval to merge or deploy. Independent review, protected-branch rules,
new-merge-commit CI and M3 live provider acceptance remain separate.

[Read exact evidence and incident procedures](m3-ci-evidence-gate.md).

## M3.13 — Admission clock integrity

The quota database now records a persistent highest accepted wall-clock bucket
in the same transaction as counters and pruning. A backward jump into an
older bucket or invalid clock makes admission and readiness fail closed (503).
A jump inside the same bucket does not reset counters. The window duration
must match the persisted duration on every connection; configure identical
limits across workers. For a legacy database, migration derives the floor from
its surviving rows; stop old binaries, back up the database and retain the
original window duration before upgrading. Mixed old/new writers are unsupported.

On clock failure, isolate the node, diagnose trusted time synchronization and
preserve the ledger. Resume only after time reaches the stored bucket and an
operator validates the cause. Never delete the ledger merely to regain budget.
A forward clock jump can still advance the floor and cause availability loss
if time is corrected backward; this is not a trusted external time source,
rollback-proof storage, or a distributed rate limiter. Ingress limits remain
mandatory. A restored/deleted database can lose its floor; external protection
and restore validation remain open M4 requirements.
