#!/usr/bin/env bash
set -euo pipefail
q() { docker exec -i "$PG_CONTAINER" psql -X -v ON_ERROR_STOP=1 -At -U postgres -d postgres "$@"; }
q -c "INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('t','r'); SELECT upaoi_acquire_lease('t','r','w',60); SELECT upaoi_register_effect('t','r','w',1,1,repeat('a',64),repeat('b',64)); SELECT upaoi_fenced_effect_transition('t','r','w',1,2,repeat('a',64),'PENDING','IN_FLIGHT'); SELECT upaoi_fenced_effect_transition('t','r','w',1,3,repeat('a',64),'IN_FLIGHT','UNKNOWN');"
docker exec "$PG_CONTAINER" pg_dump -U postgres -d postgres --format=custom > "$RUNNER_TEMP/effect-restore.dump"
docker exec "$PG_CONTAINER" createdb -U postgres effect_restored
docker exec -i "$PG_CONTAINER" pg_restore -U postgres -d effect_restored --exit-on-error < "$RUNNER_TEMP/effect-restore.dump"
restored() { docker exec -i "$PG_CONTAINER" psql -X -v ON_ERROR_STOP=1 -At -U postgres -d effect_restored "$@"; }
test "$(restored -c 'SELECT state FROM upaoi_effect_ledger')" = UNKNOWN
test "$(restored -c 'SELECT run_id FROM upaoi_effect_stream')" = r
test "$(restored -c "SELECT consistent FROM upaoi_stream_consistency('t','r')")" = t
test "$(restored -c 'SELECT next_seq FROM upaoi_execution_stream')" = 4
