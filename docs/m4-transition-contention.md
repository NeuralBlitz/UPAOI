# M4: concurrent fenced effect transition race regression

Competing sessions with the same current fence and expected sequence cannot both change the logical effect.

Disposable PostgreSQL 16 workflow only, stacked on #90. No production deployment or test success claimed. Require independent review.
