#!/usr/bin/env bash
set -euo pipefail
q() { docker exec -i "$PG_CONTAINER" psql -X -v ON_ERROR_STOP=1 -At -U postgres -d postgres "$@"; }
q -c "INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('t','r')"
q -c "BEGIN; SELECT upaoi_append_event('t','r',1,'RECEIVED','{}'); SELECT pg_sleep(1); COMMIT;" > "$RUNNER_TEMP/append-a" &
a=$!
q -c "SELECT upaoi_append_event('t','r',1,'RECEIVED','{}')" > "$RUNNER_TEMP/append-b" 2>&1 &
b=$!
set +e
wait "$a"; x=$?
wait "$b"; y=$?
set -e
test "$(( (x==0) + (y==0) ))" -eq 1
test "$(q -c "SELECT count(*) FROM upaoi_execution_event")" = 1
test "$(q -c "SELECT next_seq FROM upaoi_execution_stream")" = 2
