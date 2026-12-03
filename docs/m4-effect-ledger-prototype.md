# Prototype PostgreSQL external-effect reconciliation state ledger

Compare-and-set effect transitions forbid automatic retry of UNKNOWN outcomes. Receipt digest is a placeholder for independently verified provider evidence; it is not proof. Permissions, journal coupling, idempotency registration, fencing and recovery remain required.

This migration is an isolated M4 development prototype, not applied to production. The PostgreSQL 16 CI contract uses disposable service storage. Do not run against shared data. Independent security review and production role isolation are mandatory.
