# M3.6 — Offline, independently signed provider-record review (v0.4.8)

**State:** Implemented and tested locally using **fabricated test records**.
No real provider admin logs, live test credentials, security approval, or
production service is implied by a passing verifier.

## Security problem and review boundary

M3.5 `upaoi preflight-correlate` captures GitHub and Notion HTTP request IDs
from a controlled, read-only preflight. An HTTP response header and its local
observation JSON can be forged by a compromised worker or proxy. An independent
operator must consult original provider-side service records or authorized
provider support, not rely on the same machine that made the requests.

M3.6 verifies a **separately signed review assertion**, not the provider logs
themselves. It requires an operator-pinned **Ed25519 public key** of a separate
reviewer and a verifier-issued 256-bit challenge. The reviewer asserts that
three exact entries were found in the independent records with matching request
IDs, operation order, GET method, success status, and time window. The assertion
must include a SHA-256 digest for each original log record, which the reviewer
must archive under separate access control.

A passing signature proves only that a holder of the pinned reviewer key signed
this assertion. It **does not establish** that they consulted genuine logs,
that the logs were complete, that the service account had the requested
permissions, or that no unexpected side effects occurred.

## Separation of duties

1. **Gateway operator** runs `upaoi preflight-correlate` with separately
   provisioned short-lived staging identities and scoped GitHub/Notion read
   credentials. Save the emitted JSON in a 0600 file in private storage.
2. **Independent reviewer** obtains provider-side GitHub and Notion
   request/access records via authorized administrator/support channels;
   also obtains the IdP login and token audit trail. Compare exact resource,
   service account, tenant ACLs, operation, method, timestamp and request ID.
   Retain the original (potentially sensitive) records in a separate controlled
   evidence store and compute their SHA-256 digests. Do not insert token
   values, usernames, document text or provider response bodies in the report.
3. **Verifier operator** pins the reviewer's Ed25519 public key and a new
   independently issued 64-character lowercase hexadecimal challenge.
   The reviewer receives the original M3.5 observation and challenge, creates
   the bounded report described below, and signs it **on a different
   controlled system**. The private signing key never enters UPAOI, CI or the
   gateway host.
4. **Verifier operator** runs the command in an isolated offline environment.
   Only the observations and signed assertion are read. No network calls are
   needed or attempted. Preserve the output and reviewer credentials/authority
   record in the protected audit system.
5. **Security approver** evaluates actual provider records and IdP logs
   separately, including key rotation, provider scopes and tenant isolation.
   This script's successful result **cannot** close GitHub Issue #4, approve a
   release, or enable any write capability.

## Exact report contract

`observation.json` must contain the unchanged v0.4.7 M3.5 output:
`upaoi.m3.5.provider-request-correlation.v1`.

The signed review file consists of:

```json
{
  "schema": "upaoi.m3.6.signed-provider-review.v1",
  "payload": {
    "schema": "upaoi.m3.6.offline-provider-review.v1",
    "reviewer_key_id": "staging-reviewer-01",
    "review_challenge": "<64-lowercase-hex-digit-out-of-band-challenge>",
    "issued_at_unix": 1796130000,
    "expires_at_unix": 1796130600,
    "observation_sha256": "<SHA-256-hex-of-canonical-observation>",
    "configured_sources_digest": "<digest-from-pinned-source-policy>",
    "provider_records": [
      {
        "provider": "github",
        "operation": "repository.get",
        "provider_request_id": "<GitHub-X-GitHub-Request-Id>",
        "observed_at_unix": 1796129960,
        "http_method": "GET",
        "http_status": 200,
        "log_source": "provider_admin_export",
        "log_record_sha256": "<SHA-256-hex-of-preserved-source-entry>"
      },
      {
        "provider": "notion",
        "operation": "page.get",
        "provider_request_id": "<Notion-provider-request-id>",
        "observed_at_unix": 1796129960,
        "http_method": "GET",
        "http_status": 200,
        "log_source": "provider_support_record",
        "log_record_sha256": "<SHA-256-hex-of-preserved-source-entry>"
      },
      {
        "provider": "notion",
        "operation": "blocks.children.get",
        "provider_request_id": "<Notion-provider-request-id>",
        "observed_at_unix": 1796129960,
        "http_method": "GET",
        "http_status": 200,
        "log_source": "provider_support_record",
        "log_record_sha256": "<SHA-256-hex-of-preserved-source-entry>"
      }
    ],
    "reviewer_assertion": "RECORD_MATCH_ASSERTED_NOT_PROVEN"
  },
  "signature_b64url": "<86-character-unpadded-Ed25519-signature-base64url>"
}
```

The payload must be exactly these fields, without extras. The signature is
Ed25519 over the ASCII bytes of
`UPAOI/M3.6/INDEPENDENT-PROVIDER-REVIEW/V1\n` followed by
`json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode('utf-8')`.
The pure `reviewer_signing_bytes(payload)` function publishes these bytes for
an authorized, separate signing service. **UPAOI intentionally provides no
signing command and does not hold the reviewer's private key.** The exact
observation digest uses the same canonical encoding and SHA-256.

## Offline verifier command

Provision a pinned key and challenge through a separate trusted configuration
channel, not via untrusted CLI flags or a public API:

```bash
export UPAOI_ALLOWED_REPO='NeuralBlitz/UPAOI'
export UPAOI_ALLOWED_NOTION_PAGE='<approved UUID>'
export UPAOI_M3_REVIEWER_KID='staging-reviewer-01'
export UPAOI_M3_REVIEW_CHALLENGE='<64 lowercase hex from separate verifier>'
export UPAOI_M3_REVIEWER_ED25519_PUBLIC_KEY_B64='<raw Ed25519 public key, standard base64>'
upaoi preflight-reconcile \
  --observation-file /private/evidence/observation.json \
  --review-file /private/evidence/reviewer-signed.json
```

Both input paths must be absolute, resolve without symlinks, be regular files
owned by the verifier account with mode 0600 or stricter. JSON inputs are
bounded (32 KiB each) and duplicate keys are rejected. Output contains only
attestation and observation SHA-256 digests, assertion count and flags; never
raw provider IDs, resource IDs, tokens or source contents.

### Fail-closed checks

- Pinned reviewer key ID, exact valid Ed25519 signature and a fresh, out-of-band
  challenge (the verifier does **not** persist or consume this challenge).
- Exact three ordered, distinct request IDs and operation classes from M3.5.
- Strict schema and source-policy digest matching independently pinned
  repository and Notion page UUID, not values supplied by the gateway.
- Original observation digest, issued/expiry windows (review assertions expire
  within 24 hours), source capture age (7 days), and maximum ±10-minute event
  timestamp tolerance.
- `GET`, HTTP 200 and specific reviewer-asserted provenance labels for each
  record, with SHA-256 references to protected original entries.

The output is deliberately
`REVIEWER_ASSERTION_VERIFIED_PENDING_EXTERNAL_AUDIT` and always has
`release_approved=false`, `provider_logs_directly_accessed=false`, and
`provider_log_authenticity_independently_established=false`.

## Open gaps

- This does **not** query provider admin APIs, verify the underlying log
  signatures, or authenticate provider support statements. `log_source` fields
  are signer assertions, not mechanically confirmed evidence.
- The base `preflight-reconcile` command is still **stateless** and replayable.
  M3.7 adds a separate one-use verifier-owned challenge ledger for *this*
  review assertion, but only within an intact shared SQLite database. It does
  not prevent reuse against a different verifier or a restored old database.
  An independently retained, distributed replay register is required before
  any consequential approval inputs.
- Ed25519 key provenance, rotation, independent reviewer personnel and source
  log archive retention are operating controls external to this code.
- No live IdP, GitHub or Notion credentials were present in development or CI.
  All test evidence is synthetic and is **not** provider-side proof.
- **M3 internal-alpha gate remains NO-GO** until all other Issue #4 acceptance
  items have real, independent evidence and security signoff.

Related: [M3.5](m3-provider-correlation.md), [M3.3](m3-single-use-verifier.md),
[enterprise alpha gates](internal-alpha-gates.md),
[Issue #4](https://github.com/NeuralBlitz/UPAOI/issues/4).


## M3.7 optional one-use extension

Use [M3.7 reviewer challenge and consumption protocol](m3-review-one-time.md)
for atomic acceptance. The original M3.6 stateless command remains
non-single-use and does not gain release authority.
