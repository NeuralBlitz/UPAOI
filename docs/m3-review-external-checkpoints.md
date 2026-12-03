# M3.8 — externally signed review-ledger state checkpoints (v0.4.10)

**Scope: offline recovery inspection only.** No hosted notary, provider log
access, cryptographic proof of live access, or production deployment is supplied.
M3 staging acceptance remains **NO-GO** until live independent evidence is
collected and the security reviewer signs off.

## Threat and design

M3.7 permits only one acceptance per registered challenge in an intact private
SQLite verifier database. A backup restored to an earlier state can reintroduce
an already consumed challenge. M3.8 implements a **signed snapshot comparison**
that detects a database state different from an independently retained
checkpoint. It also supports an independently pinned minimum accepted count.

For each ledger state, the verifier streams **every** challenge row, including
issued/consumed timestamps and review digests, in deterministic byte order into
a domain-separated SHA-256 state digest. The snapshot contains only a row count,
accepted count and digest; no challenge, request ID, token, tenant or document
text. Snapshot generation uses one SQLite read transaction and rejects missing,
unsafe, replaced, corrupted or oversized (more than 50,000 entries) ledgers.

The independent checkpoint signer signs a canonical JSON payload with Ed25519.
UPAOI contains **only public-key verification code and a signing-byte protocol**,
no private signing keys. The independent operator must select, retain and
protect the newest signed statement outside the verifier's administrative
control. In the verifier's protected environment, pin the expected key ID,
public key, ledger label and minimum accepted count. **All four are mandatory**.

The checkpoint is valid at most 3600 seconds. An old signed checkpoint for an
old database can still verify unless the independently maintained minimum
accepted count excludes it. Even a correct high-water count cannot exclude a
fork at the same count without retaining the expected exact state digest.
This feature does not yet gate M3.7 `accept()` or coordinate an external
notary before each acceptance. It is an offline recovery/detection aid, **not**
a global exactly-once guarantee or a production release authorization.

## Snapshot and signature contract

The operator invokes the snapshot command on a protected verifier host:

```bash
upaoi preflight-review-ledger-snapshot \
  --review-ledger-db /private/upaoi-review/review-challenges.sqlite
```

The output has exactly these fields: `schema`, `issued_count`,
`accepted_count`, `ledger_rows_sha256`, `independently_anchored=false`, and
`release_approved=false`. The external signer receives that snapshot over a
secure channel and produces a JSON envelope:

```json
{
  "schema": "upaoi.m3.8.signed-reviewer-ledger-checkpoint.v1",
  "payload": {
    "schema": "upaoi.m3.8.reviewer-ledger-snapshot.v1",
    "checkpoint_nonce": "64-lowercase-hex-character-independent-nonce",
    "key_id": "external-checkpoint-reviewer",
    "ledger_label": "staging-review-ledger",
    "issued_at_unix": 1700000000,
    "expires_at_unix": 1700000300,
    "snapshot": {"schema": "upaoi.m3.8.reviewer-ledger-snapshot.v1", "issued_count": 1,
                 "accepted_count": 1, "ledger_rows_sha256": "64-lowercase-hex-character-digest",
                 "independently_anchored": false, "release_approved": false}
  },
  "signature_b64url": "86-character-unpadded-base64url-Ed25519-signature"
}
```

*The example placeholders are not usable valid signature fields.* The signer
MUST sign the exact bytes returned by
`nb_orchestrator.pilot_review_anchor.checkpoint_signing_bytes(payload)`;
these are UTF-8 canonical JSON (`sort_keys=True`, ASCII escaped, compact
separators) prefixed with the protocol-specific domain tag. Signing must
happen on an independently administered system, not inside the UPAOI gateway
or reviewer verifier. Sign only after confirming trusted ledger identity,
provenance, and the newest high-water mark; sign a new checkpoint after every
consequential acceptance. Maintain protected external retention/version history.

## Verification of a retained checkpoint

1. The verifier sets trusted, *non-client-controlled* configuration:
   `UPAOI_M3_REVIEW_ANCHOR_KID`,
   `UPAOI_M3_REVIEW_ANCHOR_ED25519_PUBLIC_KEY_B64` (32-byte Ed25519 public
   key, base64), `UPAOI_M3_REVIEW_ANCHOR_LEDGER_LABEL`, and
   `UPAOI_M3_REVIEW_ANCHOR_MIN_ACCEPTED` (decimal high-water mark). The last
   value must be updated independently after acceptance; merely setting `0`
   is **not rollback protection** once acceptances have occurred.
2. Transfer the current external checkpoint into a privately owned `0600`
   JSON file under an owner-controlled directory. Use absolute canonical
   paths without symlinks. **Never read credentials from the checkpoint.**
3. Run offline verification:

```bash
upaoi preflight-review-checkpoint-verify \
  --review-ledger-db /private/upaoi-review/review-challenges.sqlite \
  --review-anchor-file /private/upaoi-review/external-checkpoint.json
```

4. A successful check returns
   `EXTERNAL_SIGNED_LEDGER_CHECKPOINT_MATCH_PENDING_AUDIT`,
   `checkpoint_signature_verified=true`,
   `ledger_exact_state_verified=true`, the row counters and state digest.
   Critically it returns `external_retention_independently_proven=false`,
   `distributed_single_use_proven=false`,
   `provider_log_authenticity_independently_established=false`, and
   `release_approved=false`. No claim of successful provider execution follows.
5. A mismatch or missing/expired/tampered statement must halt the recovery
   release decision and trigger investigation. **Never auto-reset the counter,
   replace the checkpoint with the restored database's digest, or reuse an
   older still-valid signature just to get a green check.**

## Known limits and required M3 acceptance work

- This is not an immutable ledger; a privileged local writer can modify rows
  and produce a new digest. The signer is expected to be separately operated.
- A signature proves only that a pinned external signer approved a **statement**;
  the verifier cannot prove that a checkpoint was truly stored independently.
- The required minimum counter must come from an independently protected
  authority. If both the checkpoint and that counter roll back, a previously
  signed state can verify again.
- Two verifier hosts can still accept the same challenge in separate database
  copies; a shared consensus/external acceptance registry is required for
  cross-host replay protection.
- Even with a correct checkpoint, accepting a challenge creates a short
  **unanchored interval** until the external signer retains the next checkpoint.
  There is no atomic cross-system commit, distributed fence or automatic
  synchronization in this version.
- Test fixtures are synthetic. Obtain original IdP/GitHub/Notion records,
  verify source evidence on separate credentials, rehearse backup/rollback and
  signer-key rotation, and complete independent security review before closing
  [M3 Issue #4](https://github.com/NeuralBlitz/UPAOI/issues/4).

See [M3.7 one-use verifier](m3-review-one-time.md),
[M3.6 reviewer protocol](m3-independent-review.md), and
[enterprise alpha gates](internal-alpha-gates.md).
