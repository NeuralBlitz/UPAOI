BEGIN;
DO $$
BEGIN
    IF upaoi_acquire_lease('a','r','w1',60) IS DISTINCT FROM 1 THEN RAISE EXCEPTION 'first lease'; END IF;
    IF upaoi_acquire_lease('a','r','w2',60) IS NOT NULL THEN RAISE EXCEPTION 'double lease'; END IF;
    UPDATE upaoi_worker_lease SET expires_at=clock_timestamp()-interval '1 second';
    IF upaoi_acquire_lease('a','r','w2',60) IS DISTINCT FROM 2 THEN RAISE EXCEPTION 'fence generation'; END IF;
    IF upaoi_lock_valid_lease('a','r','w1',1) THEN RAISE EXCEPTION 'stale lease'; END IF;
    IF NOT upaoi_lock_valid_lease('a','r','w2',2) THEN RAISE EXCEPTION 'new lease'; END IF;
    IF upaoi_lock_valid_lease('b','r','w2',2) THEN RAISE EXCEPTION 'tenant leak'; END IF;
END $$;
ROLLBACK;
