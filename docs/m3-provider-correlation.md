# M3.5 — Read-only provider request-ID correlation (v0.4.7)

**Status:** Implemented and tested with **simulated HTTP responses only**. Not an
independent proof of GitHub or Notion access, an IdP credential test, an
enterprise security assessment, or permission to deploy.

## Objective

A successful configured M3 preflight checks an RS256 identity, tenant and two
read scopes and makes fixed read-only API requests. But the original M3.2/M3.3
HMAC receipt is a *local process assertion*. M3.5 introduces a staging-only
way for a second operator to cross-reference actual provider request IDs.

## Nonproduction operator sequence

1. Independently provision a test OIDC identity, scoped GitHub token with
   access only to the allowlisted repository, and a read-only Notion integration
   token shared with the allowlisted page. Do not use ChatGPT connector tokens.
2. Provide the original M3 environment variables through a secret broker:
   `UPAOI_OIDC_ISSUER`, `UPAOI_OIDC_AUDIENCE`, `UPAOI_OIDC_JWKS_JSON`,
   `UPAOI_OIDC_TEST_ACCESS_TOKEN`, `UPAOI_TENANT_ID`,
   `UPAOI_ALLOWED_REPO`, `UPAOI_ALLOWED_NOTION_PAGE`,
   `UPAOI_GITHUB_TOKEN`, and `UPAOI_NOTION_TOKEN`.
3. On a nonproduction host with approved TLS and restricted outbound network
   destinations, invoke `upaoi preflight-correlate` **without** `--fixture`,
   `--repo`, or `--page-id`. The CLI never accepts caller-provided provider
   reader callbacks, redirect URLs or extra endpoints. Only these requests
   can be made, in order:

   | Operation | Fixed HTTPS destination | Response ID |
   | --- | --- | --- |
   | `repository.get` | `api.github.com` (`GET /repos/{owner}/{repo}`) | `X-GitHub-Request-Id` |
   | `page.get` | `api.notion.com` (`GET /v1/pages/{page_uuid}`) | `X-Notion-Request-Id` or `X-Request-Id` |
   | `blocks.children.get` | `api.notion.com` (`GET /v1/blocks/{page_uuid}/children?page_size=25`) | Same Notion header |

4. The client accepts only HTTP 200, `application/json`, bounded objects,
   syntactically valid opaque request IDs, and the expected API source
   identity. It disallows HTTP redirects and fails with generic messages on
   timeout, 403/429, malformed responses, or a missing correlation header.
5. The JSON output contains only a timestamp, deterministic source-policy
   digest, three request IDs and their fixed operation classes. Treat those
   IDs as **private operational metadata**. Store the output in a
   separately administered evidence store, not in public CI logs or commits.
6. An independent reviewer must obtain **provider-side access records** via
   an authorized provider admin/support channel, match exact request IDs,
   service-account identities, timestamps and resource authorizations, and
   reconcile IdP authorization/rotation records and actual outbound egress.
   Record a signed human gate decision separately. If provider-side logs are
   inaccessible, the acceptance result is **BLOCKED**, not passed.

The output always reports:

```json
{
  "status": "PENDING_INDEPENDENT_PROVIDER_LOG_CORRELATION",
  "network_log_independently_reconciled": false,
  "release_approved": false
}
```

Other fields include the actual request IDs and hashes; none are secret keys
or source contents. This result is **not signed**. A compromised client,
intercepting proxy, simulated HTTP opener or malicious local operator can
fabricate provider headers. The request IDs must therefore be verified with
actual provider records in a separate trust domain. This code does not
implement that external reconciliation or prove the account has access to
provider logs.

## Automated verification

`python -m unittest discover -s tests -v` includes offline HTTP-open simulation
covering three successful operations, token/scope denial *before* any GET,
wrong source identity, missing/malformed headers, invalid content type, 206,
403/429, redirect, timeout, oversize, malformed JSON and secret leakage.
These tests **do not** call GitHub or Notion.

## Boundaries and open gate

- Credential lifecycle and egress/TLS controls require independent deployment
  configuration. The standard library HTTP implementation may inherit proxy
  settings from the host; an approved environment must control them explicitly.
- A Notion token must have only **read** capabilities; its server-side
  permission cannot be inferred from an application GET allowlist.
- Provider request IDs are correlation handles, not cryptographic signatures.
  Even an ID found in provider logs does not alone prove tenant isolation or
  absence of unsafe side effects.
- The existing v1 challenge-bound HMAC receipt and M3.3 verifier ledger remain
  separate; no automatic promotion from this correlation output is allowed.
- **Issue [#4](https://github.com/NeuralBlitz/UPAOI/issues/4) remains OPEN** until
  actual IdP, service, key rotation, incident and security review evidence exists.

Protocol references:
[GitHub REST response headers](https://docs.github.com/en/rest/using-the-rest-api/getting-started-with-the-rest-api),
[Notion official SDK request-ID handling](https://github.com/makenotion/notion-sdk-js/blob/main/src/errors.ts).
