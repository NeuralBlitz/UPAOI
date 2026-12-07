# Operations: exclusive SQLite online backup helper

Use SQLite's backup API rather than copying a live database file. Operator-controlled private directory mandatory; backup may contain sensitive data, no encryption or deadline guarantee. Never overwrite destination; test is not a production restore drill.

Stacked on #89. Operator tooling only; pending hosted verification and independent review.
