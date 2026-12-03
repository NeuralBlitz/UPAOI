# M4: transactional fenced effect adapter with stale-owner integration test

Uses actual SQL function in an independent savepoint; stale owner cannot advance sequence. Caller controls authorization and transaction.

Stacked on #90. Dedicated disposable PostgreSQL driver CI, no production role, gateway wiring or live dispatch. Caller owns transaction; no implicit retries. Require hosted verification and independent review.
