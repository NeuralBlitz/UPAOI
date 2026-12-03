# M4: atomic effect registration and immutable payload binding

Atomic registration, stream association and journal append; duplicate keys require operator reconciliation, not automatic reuse.

Stacked on PR #52. Disposable PostgreSQL 16 only. Not deployed or wired to the gateway; independent review, permission design and concurrent tests required.
