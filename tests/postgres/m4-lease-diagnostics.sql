BEGIN;
SELECT upaoi_acquire_lease('a','r','w',60);
SELECT upaoi_acquire_lease('a','r2','w',60);
SELECT upaoi_acquire_lease('b','r','w',60);
UPDATE upaoi_worker_lease SET expires_at=clock_timestamp()-interval '1 hour' WHERE tenant_id='a' AND run_id='r';
DO $$ BEGIN
 IF (SELECT total_leases FROM upaoi_lease_diagnostics('a')) IS DISTINCT FROM 2::bigint THEN RAISE EXCEPTION 'tenant count'; END IF;
 IF (SELECT expired_leases FROM upaoi_lease_diagnostics('a')) IS DISTINCT FROM 1::bigint THEN RAISE EXCEPTION 'expiry count'; END IF;
 IF (SELECT max_generation FROM upaoi_lease_diagnostics('none')) IS DISTINCT FROM 0::bigint THEN RAISE EXCEPTION 'empty'; END IF;
END $$;
ROLLBACK;