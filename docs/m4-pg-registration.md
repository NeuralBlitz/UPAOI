# M4: PostgreSQL effect registration adapter with driver regression

Exercises actual psycopg parameter binding and caller-owned rollback.

Stacked on #90. Dedicated disposable PostgreSQL driver CI, no production role, gateway wiring or live dispatch. Caller owns transaction; no implicit retries. Require hosted verification and independent review.
