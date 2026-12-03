# M4 fenced effect transitions — integrated prototype

This draft combines the exact original blobs from PRs #43, #44 and #45 with a new binding table and transactional integration contract. Apply the journal, fencing and effect-ledger migrations before the fenced-effects migration, on disposable PostgreSQL 16 only.

A worker operation locks its lease row, checks the generation and expiration, locks the effect-to-stream binding, changes the effect state by compare-and-set, and appends an event with the expected stream sequence. A failed append aborts the preceding effect transition. UNKNOWN cannot transition back to IN_FLIGHT. No provider call occurs.

The supplied SQL regression covers wrong stream, wrong tenant, stale sequence rollback, stale worker, UNKNOWN retry rejection and verified terminal transition. It exercises a single transaction; it is not evidence of multiprocess contention or restart recovery. Lease validity is checked at the locked operation boundary, not a guarantee about physical completion time.

## Remaining mandatory controls

- Isolate schema ownership; revoke default PUBLIC function execution and direct table writes from application principals. SECURITY INVOKER functions currently assume trusted callers; raw functions and direct writes can bypass this integration contract. Tenant identifiers are not authenticated by these SQL functions.
- Establish an authorized registration path for immutable effect bindings, with least-privilege roles and actual tenant policies; test role bypass and table mutation.
- Verify the receipt independently; the digest accepted by the prototype is not proof of a provider response.
- Test two independent sessions, lock contention/deadlocks, transaction abort and process failure; use one fenced effect per transaction and a consistent lock order.
- Add journal projection for EFFECT_TRANSITION, authenticated runtime integration, backup/restore and database clock policy.
- No exactly-once external execution, production approval or permission to perform consequential provider writes is claimed.

The combined draft is an alternative to merging the constituent prototypes independently. Reconcile all source PRs if adopted; never merge duplicate implementations blindly. Require every dedicated PostgreSQL workflow, standard CI and independent review.
