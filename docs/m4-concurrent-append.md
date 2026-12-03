# M4: two-session journal sequence contention regression

Two independent sessions contend for sequence 1; exactly one succeeds. This is a bounded contention test, not a general performance benchmark.

Dedicated workflow uses a disposable PostgreSQL service; never run against real records. Stacked on #52, pending CI and independent review.
