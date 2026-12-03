BEGIN;
INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('a','r');
DO $$ BEGIN
 BEGIN PERFORM upaoi_acquire_lease('b','r','w',60); RAISE EXCEPTION 'foreign stream admitted';
 EXCEPTION WHEN foreign_key_violation THEN NULL; END;
 IF upaoi_acquire_lease('a','r','w',60) IS DISTINCT FROM 1 THEN RAISE EXCEPTION 'valid stream rejected'; END IF;
END $$;
ROLLBACK;