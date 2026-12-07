BEGIN;
INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('a','r'),('b','r');
SELECT upaoi_append_event('a','r',1,'RECEIVED','{}');
SELECT upaoi_append_event('a','r',2,'RUNNING','{}');
SELECT upaoi_append_event('b','r',1,'RECEIVED','{}');
DO $$ BEGIN
 IF (SELECT array_agg(seq ORDER BY seq) FROM upaoi_event_page('a','r',0,1)) IS DISTINCT FROM ARRAY[1::bigint] THEN RAISE EXCEPTION 'page'; END IF;
 IF (SELECT array_agg(seq) FROM upaoi_event_page('a','r',1,100)) IS DISTINCT FROM ARRAY[2::bigint] THEN RAISE EXCEPTION 'resume'; END IF;
 BEGIN PERFORM * FROM upaoi_event_page('a','r',0,1001); RAISE EXCEPTION 'unbounded page'; EXCEPTION WHEN invalid_parameter_value THEN NULL; END;
END $$;
ROLLBACK;