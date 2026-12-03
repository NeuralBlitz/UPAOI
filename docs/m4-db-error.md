# M4: classify PostgreSQL transaction failures conservatively

Separates SQL contention, denial and ambiguous commit failures. Never treats an ambiguous commit as permission to replay.

Standalone M4 prototype; require hosted CI and independent review.
