BEGIN;
SELECT upaoi_acquire_lease('t','r','w',60);
DO $$ BEGIN
 BEGIN UPDATE upaoi_worker_lease SET worker_id='wrong'; RAISE EXCEPTION 'same generation changed worker';
 EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL; END;
 BEGIN DELETE FROM upaoi_worker_lease; RAISE EXCEPTION 'lease deleted';
 EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL; END;
 UPDATE upaoi_worker_lease SET expires_at=clock_timestamp()-interval '1 second';
 IF upaoi_acquire_lease('t','r','w2',60) IS DISTINCT FROM 2 THEN RAISE EXCEPTION 'generation'; END IF;
 BEGIN UPDATE upaoi_worker_lease SET generation=1; RAISE EXCEPTION 'generation decreased';
 EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL; END;
END $$;
ROLLBACK;