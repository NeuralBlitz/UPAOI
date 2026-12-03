# M4: two-session worker lease acquisition contention regression

Independent competing sessions must produce one accepted generation and one rejection, without requiring a particular winner.

Dedicated workflow uses a disposable PostgreSQL service; never run against real records. Stacked on #52, pending CI and independent review.
