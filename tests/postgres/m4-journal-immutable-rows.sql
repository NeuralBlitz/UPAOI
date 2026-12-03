BEGIN;
INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('t','r');
SELECT upaoi_append_event('t','r',1,'RECEIVED','{}');
DO $$ BEGIN
 BEGIN UPDATE upaoi_execution_event SET payload='{"tampered":true}'; RAISE EXCEPTION 'mutation allowed';
 EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL; END;
 BEGIN DELETE FROM upaoi_execution_event; RAISE EXCEPTION 'delete allowed';
 EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL; END;
 BEGIN TRUNCATE upaoi_execution_event; RAISE EXCEPTION 'truncate allowed';
 EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL; END;
 IF (SELECT count(*) FROM upaoi_execution_event) <> 1 THEN RAISE EXCEPTION 'row lost'; END IF;
END $$;
ROLLBACK;