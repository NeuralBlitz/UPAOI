# M4: protect registered effect identity from mutation

Blocks ordinary update/delete of immutable effect identity while preserving state transitions. Does not protect against owner-level DDL or TRUNCATE; role controls remain mandatory.

Stacked on #52. Disposable prototype only. Pending CI and review.
