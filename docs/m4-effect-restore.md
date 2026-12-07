# M4: restore verification for unresolved effects and stream bindings

Verify unresolved state, binding and event continuity survive logical backup/restore; never treats restored leases as authority.

Disposable PostgreSQL 16 workflow only, stacked on #90. No production deployment or test success claimed. Require independent review.
