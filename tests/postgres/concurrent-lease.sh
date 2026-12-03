#!/usr/bin/env bash
set -euo pipefail
q() { docker exec -i "$PG_CONTAINER" psql -X -v ON_ERROR_STOP=1 -At -U postgres -d postgres "$@"; }
q -c "SELECT coalesce(upaoi_acquire_lease('t','r','a',60),0)" > "$RUNNER_TEMP/lease-a" &
a=$!
q -c "SELECT coalesce(upaoi_acquire_lease('t','r','b',60),0)" > "$RUNNER_TEMP/lease-b" &
b=$!
wait "$a"; wait "$b"
test "$(sort "$RUNNER_TEMP/lease-a" "$RUNNER_TEMP/lease-b" | tr '\n' ' ')" = "0 1 "
test "$(q -c "SELECT count(*) FROM upaoi_worker_lease")" = 1
test "$(q -c "SELECT generation FROM upaoi_worker_lease")" = 1
