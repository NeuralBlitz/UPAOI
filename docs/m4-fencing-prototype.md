# Prototype PostgreSQL monotonic worker lease fencing

Prototype acquisition and row-lock validation. The fence must be checked in the same transaction as a protected state mutation; the current engine is not wired to it. Database time, privileges, lease renewal, external effect fencing and distributed contention are unresolved.

This migration is an isolated M4 development prototype, not applied to production. The PostgreSQL 16 CI contract uses disposable service storage. Do not run against shared data. Independent security review and production role isolation are mandatory.
