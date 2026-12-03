#!/usr/bin/env bash
set -euo pipefail
q() { docker exec -i "$PG_CONTAINER" psql -X -v ON_ERROR_STOP=1 -At -U postgres -d postgres "$@"; }
q -c "INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('t','r'); SELECT upaoi_append_event('t','r',1,'RECEIVED','{}'); SELECT upaoi_acquire_lease('t','r','w',60);"
docker exec "$PG_CONTAINER" pg_dump -U postgres -d postgres --format=custom > "$RUNNER_TEMP/m4-backup.dump"
docker exec "$PG_CONTAINER" createdb -U postgres restored
docker exec -i "$PG_CONTAINER" pg_restore -U postgres -d restored --exit-on-error < "$RUNNER_TEMP/m4-backup.dump"
restored() { docker exec -i "$PG_CONTAINER" psql -X -v ON_ERROR_STOP=1 -At -U postgres -d restored "$@"; }
test "$(restored -c "SELECT event_type FROM upaoi_execution_event WHERE tenant_id='t' AND run_id='r' AND seq=1")" = RECEIVED
test "$(restored -c "SELECT next_seq FROM upaoi_execution_stream")" = 2
test "$(restored -c "SELECT generation FROM upaoi_worker_lease")" = 1
test "$(restored -c "SELECT upaoi_append_event('t','r',2,'RUNNING','{}')")" = 2
