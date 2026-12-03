BEGIN;
DO $$ BEGIN
 IF upaoi_acquire_lease('t','r','w',60) IS DISTINCT FROM 1 THEN RAISE EXCEPTION 'acquire'; END IF;
 IF upaoi_renew_lease('t','r','wrong',1,60) THEN RAISE EXCEPTION 'wrong owner'; END IF;
 IF NOT upaoi_renew_lease('t','r','w',1,60) THEN RAISE EXCEPTION 'renew'; END IF;
 IF NOT upaoi_retire_lease('t','r','w',1) THEN RAISE EXCEPTION 'retire'; END IF;
 IF upaoi_renew_lease('t','r','w',1,60) THEN RAISE EXCEPTION 'revived'; END IF;
 IF upaoi_acquire_lease('t','r','w2',60) IS DISTINCT FROM 2 THEN RAISE EXCEPTION 'generation'; END IF;
 IF upaoi_retire_lease('t','r','w',1) THEN RAISE EXCEPTION 'stale retire'; END IF;
END $$;
ROLLBACK;
