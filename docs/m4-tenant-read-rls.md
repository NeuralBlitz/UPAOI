# M4: tenant-bound PostgreSQL read policies and denial tests

Dedicated login identity mapping uses session_user; no client-set session variable is trusted. RLS covers stream/event SELECT only. Superusers and owners bypass it. Do not use shared login roles or allow role membership that bypasses these policies.

Stacked on #52. Disposable prototype only. Pending CI and independent security review; never apply to production.
