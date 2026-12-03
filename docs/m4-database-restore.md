# M4: disposable PostgreSQL logical backup and restore verification

Disposable logical restore smoke test verifies rows and next sequence, not a production DR drill. Restored lease time is not authority to resume work.

Dedicated workflow uses a disposable PostgreSQL service; never run against real records. Stacked on #52, pending CI and independent review.
