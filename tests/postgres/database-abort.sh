#!/usr/bin/env bash
set -euo pipefail
q() { docker exec -i "$PG_CONTAINER" psql -X -v ON_ERROR_STOP=1 -At -U postgres -d postgres "$@"; }
q -c "INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('t','r')"
# Session closes without COMMIT. PostgreSQL must roll back both insert and counter.
printf '%s\n' "BEGIN;" "SELECT upaoi_append_event('t','r',1,'RECEIVED','{}');" | q
test "$(q -c "SELECT count(*) FROM upaoi_execution_event")" = 0
test "$(q -c "SELECT next_seq FROM upaoi_execution_stream")" = 1
test "$(q -c "SELECT upaoi_append_event('t','r',1,'RECEIVED','{}')")" = 1
