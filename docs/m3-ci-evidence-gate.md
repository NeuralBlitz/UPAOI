# M3.11 — Exact-commit GitHub CI evidence gate (v0.4.13)

**Purpose.** Do not confuse a queued, failed, stale, or missing GitHub Actions job with a successful CI result. This command checks **read-only GitHub REST evidence** for the *current* UPAOI pull request and for its exact current `main` base. It never merges a pull request, changes GitHub settings, approves a security review, or deploys a service.

## Operator usage

First confirm the two exact, full-length Git commit SHAs using independently authenticated GitHub access. Then run:

```bash
upaoi ci-premerge \
  --pr-number 22 \
  --expected-head 4911462c4daef140a5b88ebfe6d7dd5a5ee872e5 \
  --expected-main 64372475402f263ef5b2a7539ce926e18d3941a0
```

The SHAs above are historical **examples**, not expected current values. The command accepts only `NeuralBlitz/UPAOI`. It queries only `https://api.github.com` through bounded GET requests, blocks redirects, and optionally uses a separately provisioned **read-only** `UPAOI_GITHUB_TOKEN` to avoid low anonymous REST limits. Keep tokens out of shell arguments, committed files and CI logs.

The command exits **0** and prints `CI_EVIDENCE_VERIFIED` only when all checks below pass; it exits **2** and prints `HOLD` for unavailable, queued, failed or stale CI or ref evidence. Configuration argument errors also fail without network calls. The output contains only PR number, commit SHAs, decision code and a generic reason; it never prints authentication tokens or API body details.

## Required evidence

- GitHub says the PR is open, non-draft, and mergeable; its head and base repos are **both** `NeuralBlitz/UPAOI` (fork substitution rejected).
- The PR head SHA matches the supplied expected 40-hex SHA, its target is `main`, and its base SHA equals the supplied expected `main` SHA; GitHub's current `refs/heads/main` must match that SHA too.
- On **that exact main SHA**, the latest matching `Test UPAOI` `push` workflow run has `status=completed` and `conclusion=success`.
- On **that exact PR SHA**, the latest matching `Test UPAOI` `pull_request` workflow run has `status=completed` and `conclusion=success`.
- Each selected run's **entire** GitHub job listing consists of the three successful, completed jobs named `unit-tests (3.10)`, `unit-tests (3.12)`, and `unit-tests (3.13)`. Duplicate names, missing jobs, incomplete pages or any failure produce HOLD.
- A newer queued/failed matching run overrides an older successful run. Missing or malformed API evidence fails closed. Run and job counts must exactly match the returned rows; duplicate matching run IDs and invalid job names are rejected.
- After the two CI checks succeed, PR identity and the current main ref are fetched again. Any intervening change detected by these reads produces HOLD. This narrows, but does not eliminate, the race before merge.

**Scope:** This is an **advisory CI evidence check**, not an enforcement control. There remains a TOCTOU interval between a successful check and a GitHub merge. Recheck immediately before any merge, use GitHub's `expected_head_sha` compare-and-swap in the merge request, and independently verify the new `main` commit and its own hosted CI. GitHub branch protection, code-owner review, vulnerability scanning, deployment policies and authorized human security approval remain separate controls. It does not assert production readiness.

**Operational incident note:** GitHub reported a December 2, 2026 webhooks/Actions incident and some events needing replay. Runs triggered after it were observed queued. Do not attribute any particular queue to the incident without GitHub evidence; do not change code merely to claim a pending check passed. A run that cannot be fetched or is queued is HOLD, not a passing check.

## Limitations and failure scenarios

This tool trusts authenticated TLS to GitHub REST, the public API's run/job metadata, and the operator-provided exact SHAs. It does **not** validate the source code commit hash independently against a pinned transparency log or prove the workflow configuration itself is secure. Its fixed workflow and job names must be updated deliberately if the CI matrix changes. Large/paginated API responses fail closed rather than silently treating incomplete evidence as passing. Availability of public unauthenticated GitHub REST is not guaranteed; network failures are HOLD.

For M3 internal alpha, original IdP/provider records, independently protected audit anchors and security signoff are still required under [issue #4](https://github.com/NeuralBlitz/UPAOI/issues/4).
