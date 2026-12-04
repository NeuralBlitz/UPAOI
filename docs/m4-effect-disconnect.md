# M4: uncommitted effect transition disconnect rollback regression

Disconnect before commit must roll back both transition and event; external calls are deliberately absent.

Disposable PostgreSQL 16 workflow only, stacked on #90. No production deployment or test success claimed. Require independent review.
