# Prototype PostgreSQL ordered execution journal

An expected-sequence compare-and-set append primitive and per-tenant streams. Not yet append-only by privilege enforcement; migration owner/role design, RLS, replay projection, concurrency and backup testing remain required.

This migration is an isolated M4 development prototype, not applied to production. The PostgreSQL 16 CI contract uses disposable service storage. Do not run against shared data. Independent security review and production role isolation are mandatory.
