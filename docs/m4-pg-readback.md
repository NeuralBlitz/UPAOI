# M4: parameterized journal read-back and sequence validation

Bounded read-back using a trusted caller-supplied tenant binding; not an independent authorization check.

Stacked on #90. Dedicated disposable PostgreSQL driver CI, no production role, gateway wiring or live dispatch. Caller owns transaction; no implicit retries. Require hosted verification and independent review.
