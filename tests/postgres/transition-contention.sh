#!/usr/bin/env bash
set -euo pipefail
q() { docker exec -i "$PG_CONTAINER" psql -X -v ON_ERROR_STOP=1 -At -U postgres -d postgres "$@"; }
q -c "INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('t','r'); SELECT upaoi_acquire_lease('t','r','w',60); SELECT upaoi_register_effect('t','r','w',1,1,repeat('a',64),repeat('b',64));"
sql="SELECT upaoi_fenced_effect_transition('t','r','w',1,2,repeat('a',64),'PENDING','IN_FLIGHT')"
q -c "$sql" > "$RUNNER_TEMP/transition-a" 2>&1 & a=$!
q -c "$sql" > "$RUNNER_TEMP/transition-b" 2>&1 & b=$!
set +e
wait "$a"; x=$?
wait "$b"; y=$?
set -e
test "$(( (x==0) + (y==0) ))" -eq 1
test "$(q -c 'SELECT state FROM upaoi_effect_ledger')" = IN_FLIGHT
test "$(q -c 'SELECT count(*) FROM upaoi_execution_event')" = 2
test "$(q -c 'SELECT next_seq FROM upaoi_execution_stream')" = 3
