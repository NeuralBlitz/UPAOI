# M4: disconnected transaction rollback regression

A session disconnect without commit must not leave a sequence gap. Does not simulate host power loss or provider failure.

Dedicated workflow uses a disposable PostgreSQL service; never run against real records. Stacked on #52, pending CI and independent review.
