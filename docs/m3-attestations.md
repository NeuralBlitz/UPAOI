# UPAOI M3.2 — Challenge-bound read-only process evidence

**Release gate:** IMPLEMENTED IN CODE / OFFLINE TESTED. NOT LIVE VERIFIED OR DEPLOYED.

The receipt is authenticated with a **separate operator-managed HMAC key**. It
records the runtime's claim that a configured, tenant-verified RS256 token and
allowlisted GitHub/Notion read-only sources passed the preflight. It does not
cryptographically prove that external provider APIs were actually reached.

## Operator workflow

1. In a **separate verifier environment**, run `upaoi preflight-challenge` and
   store the resulting unpredictable challenge in a protected evidence ledger.
2. Provision an identity-provider test JWT, explicit GitHub and Notion
   read-only credentials and exact source/tenant allowlists through a protected
   runtime secret broker (not ChatGPT plugin tokens). The HMAC evidence key
   `UPAOI_EVIDENCE_KEY_HEX` is independent from `UPAOI_AUDIT_KEY_HEX`.
3. In the **approved nonproduction test runtime**, run
   `upaoi preflight-attest --challenge <trusted-challenge>`. This invokes the
   configured live preflight and emits a JSON receipt on stdout, with no source
   content or credentials; store it in a protected operator evidence store.
4. In the **operator verifier environment**, provide the pinned issuer,
   audience, tenant, exact source IDs and evidence key; run
   `upaoi preflight-verify --challenge <trusted-challenge> --evidence-file /read-only/evidence.json`.
   All fields, signature, source/identity bindings, challenge and <=300-second
   validity are checked. A different tenant, source, challenge, key, or expiry
   fails. The verifier does not need any bearer or API tokens.
5. Reconcile the receipt with independently obtained IdP session logs, GitHub
   and Notion access logs, key rotation records, egress policy, test clock and
   redacted application metrics. Store this reconciliation in a separate
   trust domain. Do not accept the signed process receipt by itself as proof
   of provider access, tenant security, or production readiness.

## Boundary conditions

- The `preflight-attest` CLI **cannot** use `--fixture` and cannot take
  caller-supplied live allowlists. Source and identity policy are loaded only
  from protected environment configuration. Test code may inject read-only
  mock transports, which proves only contract behavior, not network access.
- HMAC authentication is symmetric and **not third-party nonrepudiation**.
  Whoever holds the evidence key can forge a process receipt; protect it
  separately and rotate by operator procedure.
- A challenge cannot be treated as a secret token. A receipt is scoped by
  challenge, source and tenant profile, and expires after five minutes.
- The evidence file is never written by the service. The verifier only reads
  a bounded, absolute, non-symlink JSON file.
- Provider GET calls currently have no independent external access receipt.
  **M3.2 live verification remains BLOCKED** pending operator credentials,
  restricted egress, separate audit storage, and cross-checked access logs.


## New M3.3 replay-defense option

For **durable single-use verifier acceptance**, prefer the verifier-owned
`preflight-issue` / `preflight-verify-once` commands and the complete
[operator protocol](m3-single-use-verifier.md). The original
`preflight-challenge` / `preflight-verify` flow is stateless and therefore
does **not** prevent repeated acceptance of a valid receipt during its TTL.
