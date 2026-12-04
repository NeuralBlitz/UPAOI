# M4: concurrent effect registration race regression

Two independent sessions race registration of one logical effect. Exactly one commit must bind the effect, stream and event.

Disposable PostgreSQL 16 workflow only, stacked on #90. No production deployment or test success claimed. Require independent review.
