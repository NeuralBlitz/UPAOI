BEGIN;
INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('t','r'),('t','empty');
DO $$ BEGIN
 IF NOT (SELECT consistent FROM upaoi_stream_consistency('t','empty')) THEN RAISE EXCEPTION 'empty'; END IF;
 PERFORM upaoi_append_event('t','r',1,'RECEIVED','{}');
 PERFORM upaoi_append_event('t','r',2,'RUNNING','{}');
 IF NOT (SELECT consistent FROM upaoi_stream_consistency('t','r')) THEN RAISE EXCEPTION 'valid'; END IF;
 DELETE FROM upaoi_execution_event WHERE tenant_id='t' AND run_id='r' AND seq=1;
 IF (SELECT consistent FROM upaoi_stream_consistency('t','r')) THEN RAISE EXCEPTION 'gap missed'; END IF;
 IF EXISTS(SELECT 1 FROM upaoi_stream_consistency('other','r')) THEN RAISE EXCEPTION 'wrong stream'; END IF;
END $$;
ROLLBACK;
