# M3.7 — verifier-owned one-time independent reviewer acceptance (v0.4.9)

**State:** implemented and tested with synthetic, offline input. No live
IdP, GitHub/Notion provider log or security-approval evidence was consulted.
The M3 controlled internal alpha remains **NO-GO**.

## Problem and scope

M3.6 verified an independent reviewer's Ed25519 signature but accepted the
same signed statement repeatedly within its validity window. M3.7 adds a
**separate verifier-owned, private SQLite challenge ledger**, not shared with
the gateway and not shared with the M3.3 process-receipt ledger. The ledger
binds each random 256-bit challenge to the canonical M3.5 observation SHA-256,
operator-pinned source-policy digest, fixed reviewer key ID and fingerprint of
the trusted Ed25519 public key. No provider token, user claims, raw request IDs,
private reviewer signing key or source text is retained in the ledger.

`BEGIN IMMEDIATE` serializes competing verifier processes, permitting at most
one successful acceptance in one intact shared ledger. Invalid signatures and
policy mismatch roll back without consumption. Challenges expire after
**30 minutes**. A challenge MUST originate from this verifier ledger after
the observation exists, NOT from a gateway, observation JSON or review payload.

## Operator procedure (offline)

1. Use a **different operator host** from the UPAOI gateway. Create a private
   owner-controlled directory (`0700`) and store both evidence files as regular
   owner-owned `0600` files with absolute canonical paths and no symlinks.
   Protect the DB, its SQLite WAL sidecars and backups. Do not reuse a gateway
   execution/quota/audit/keyset DB.
2. Independently pin `UPAOI_ALLOWED_REPO`, `UPAOI_ALLOWED_NOTION_PAGE`,
   `UPAOI_M3_REVIEWER_KID` and
   `UPAOI_M3_REVIEWER_ED25519_PUBLIC_KEY_B64` in trusted configuration.
   **Unset** `UPAOI_M3_REVIEW_CHALLENGE` for this database-backed command;
   alternatively it must exactly match the registered challenge at accept.
3. Obtain a bounded M3.5 observation from independently controlled staging
   evidence. Issue an M3.7 challenge:

```bash
install -d -m 700 /private/upaoi-review
upaoi preflight-review-issue \
  --observation-file /private/upaoi-review/observation.json \
  --review-ledger-db /private/upaoi-review/review-challenges.sqlite
```

4. Transfer the resulting challenge through an approved secure channel to a
   separately controlled reviewer. They must obtain genuine provider records,
   compare the three request IDs and source policy, archive original records
   independently, and sign the M3.6 report with a **separately held** private
   signing key. Do not place that key on the gateway or verifier.
5. Verify and consume the signed assertion only once:

```bash
upaoi preflight-review-verify-once \
  --observation-file /private/upaoi-review/observation.json \
  --review-file /private/upaoi-review/signed-review.json \
  --review-ledger-db /private/upaoi-review/review-challenges.sqlite
```

The output contains SHA-256 digests, count, timestamp, the flag
`challenge_consumed=true`, `single_use=true`, and status
`REVIEWER_ASSERTION_VERIFIED_ONCE_PENDING_EXTERNAL_AUDIT`. It never discloses
raw request IDs, source names, token material, the challenge or signer key.
**It always reports `release_approved=false` and
`provider_log_authenticity_independently_established=false`.**

6. A second verifier invocation with the same review is rejected even if the
   signature is valid. The legacy `preflight-reconcile` is **stateless** and
   remains replayable; do not confuse its output with the new one-use result.

## Fail-closed behavior

- Missing/uninitialized database when accepting, unreadable private input,
  unsafe directory/file modes, relative paths, symlinks, hardlinks, file
  replacement during a verifier session, locked DB or malformed schema.
- Unknown/expired/consumed challenge, a forged or wrong review signature,
  a changed observation, source policy, reviewer ID/public key, timestamp
  or provider record.
- A configured `UPAOI_M3_REVIEW_CHALLENGE` that disagrees with the
  independently registered challenge.

## Boundaries and acceptance gates

- **Single-use is per intact SQLite database only.** Database rollback,
  snapshots, destroyed/restored ledgers, compromised operator credentials,
  or independent verifier hosts using divergent databases can re-accept an
  assertion. Store an independently retained append-only receipt / register
  and test restoration and failover before any consequential approval flow.
- Challenge issuance relies on private operator access, not Internet-facing
  authentication or a hosted signing/authorization service.
- A verified Ed25519 signature attests that a reviewer made a statement;
  source log digests and `provider_admin_export` labels are **not** mechanically
  checked against original provider record bytes.
- This workflow has **no network calls, no provider writes, no live IdP** and
  no production release authority. Independent provider-admin audit,
  credential vault, key custody/rotation, incident drills and security signoff
  remain required for [M3 Issue #4](https://github.com/NeuralBlitz/UPAOI/issues/4).

Related: [M3.6 signed reviews](m3-independent-review.md),
[M3.3 distinct one-use process receipts](m3-single-use-verifier.md),
[enterprise alpha gates](internal-alpha-gates.md).
