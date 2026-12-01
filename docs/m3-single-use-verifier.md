# UPAOI M3.3 — Verifier-owned single-use challenge acceptance

**Release gate:** implemented and offline-tested, but not live-provider validated or
approved for production. This extends the M3.2 receipt contract; it is not a
replacement for independent provider-side proof.

## Threat model and guarantee

The v0.4.4 process-attestation signature, verifier challenge, and five-minute
expiry protect the receipt against tampering and indefinite reuse. A stateless
verifier can, however, accept the same valid receipt multiple times before
expiry. This milestone adds a **separate operator-owned SQLite ledger** that
makes the challenge one-time **at that verifier database**.

It does **not** guarantee global exactly-once acceptance across multiple
verifier stores, protect a database against a privileged malicious operator,
prove an external GitHub or Notion call happened, or authorize production
writes, merges, or deployments. The receipt remains an HMAC-based **process
assertion** with `release_approved: false`.

## Operator-only workflow (staging)

Use a dedicated verifier host or isolated verifier process and a **private
absolute directory** owned by the operator, mode 0700. Example:

```sh
install -d -m 700 "$HOME/.upaoi-verifier"
export UPAOI_EVIDENCE_KEY_HEX='...from protected secret manager...'
export UPAOI_OIDC_ISSUER='https://your-test-idp.example/'
export UPAOI_OIDC_AUDIENCE='upaoi-internal-alpha'
export UPAOI_TENANT_ID='your-tenant'
export UPAOI_ALLOWED_REPO='NeuralBlitz/UPAOI'
export UPAOI_ALLOWED_NOTION_PAGE='your-allowlisted-page-uuid'

upaoi preflight-issue --challenge-db "$HOME/.upaoi-verifier/challenges.sqlite"
```

The `preflight-issue` JSON output includes a fresh 256-bit hex challenge,
issuance and expiry times, and `one_time: true`. An invalid policy configuration
or a nonprivate database path prevents issuance. The database stores **only**
challenge and hashed policy bindings, timestamps, and an accepted receipt SHA-256
— **never JWTs, provider tokens, source content, or HMAC signing keys**.

Give the challenge to the separately configured **read-only staging runtime**.
That runtime must run a genuine authorized preflight to emit a receipt:

```sh
upaoi preflight-attest --challenge "$CHALLENGE" > receipt.json
```

Store the receipt at a protected **absolute non-symlink** file on the verifier
host. After independently confirming the expected staging exercise, run:

```sh
upaoi preflight-verify-once \
  --challenge-db "$HOME/.upaoi-verifier/challenges.sqlite" \
  --challenge "$CHALLENGE" \
  --evidence-file /private/evidence/receipt.json
```

A successful first call returns an `accepted: true` / `single_use: true`
record, alongside `release_approved: false` and
`live_provider_independently_verified: false`. Retrying with the same challenge
**fails**. Invalid, expired, mismatched or unregistered receipts do not consume
unrelated challenges. Separate verifier processes sharing the same SQLite DB
serialize acceptance with `BEGIN IMMEDIATE` and guarded `UPDATE`.

The previous `preflight-challenge` and `preflight-verify` commands remain for
legacy offline exploration. They are **stateless** and do not provide the new
single-use acceptance guarantee.

## Operations and caveats

- The verifier directory and database must be owned by the current Unix user;
  parent directory mode 0700 and DB mode 0600. Missing verification databases,
  symlinks, relative paths and group/world-readable databases fail closed.
- SQLite uses WAL and FULL synchronous commits. Put all DB/sidecars on a
  supported local filesystem with durable fsync semantics; avoid NFS/SMB.
- Every acceptance requires the existing M3.2 signature, challenge, source,
  tenant-profile, timestamp and receipt validations **before** consuming.
- The verifier ledger must be separate from the producer's trust domain.
  If a verifier's database or HMAC key is compromised, attestations lose trust.
- Back up/replicate the verifier evidence to immutable operator-controlled
  storage; this prototype does not perform automatic backup, retention, or
  cross-region consensus. A deleted ledger can eliminate replay history.
- Monitor clock synchronization, filesystem permissions, SQLite busy errors,
  and transaction failures. Any unavailable ledger means **deny acceptance**.
- Verify actual provider activity independently using IdP logs, provider
  audit events, network egress records, tenant grants, and security review.
- Operator CLI examples are illustrative; never place real secrets in scripts,
  version control, GitHub Actions, model prompts, or public documentation.

## Evidence and acceptance tests

`python -m unittest discover -s tests -v` covers the old suite and new
adversarial verifier tests: duplicate and cross-process replay; racing
verifiers; invalid signatures without consumption; mismatched tenants/sources;
expiry; backdating; unknown challenges; private filesystem rules; and real
subprocess CLI issuance and single-use verification. The workflow is fully
offline and uses synthetic GitHub/Notion readers in tests only.

**Next enterprise release gate:** staging IdP integration, independent provider
access receipts, durable backup/retention of verifier ledgers, identity-bound
operator approval and external security review. No production or side-effecting
capabilities are activated by this milestone.
