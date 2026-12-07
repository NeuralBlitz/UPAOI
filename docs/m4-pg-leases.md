# M4: typed PostgreSQL lease lifecycle adapter

Typed handling of nullable acquisition result and boolean retirement, using the real database driver.

Stacked on #90. Dedicated disposable PostgreSQL driver CI, no production role, gateway wiring or live dispatch. Caller owns transaction; no implicit retries. Require hosted verification and independent review.
