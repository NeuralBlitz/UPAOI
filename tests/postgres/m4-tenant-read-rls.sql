BEGIN;
CREATE ROLE upaoi_test_reader_a NOLOGIN IN ROLE upaoi_m4_reader;
CREATE ROLE upaoi_test_reader_unknown NOLOGIN IN ROLE upaoi_m4_reader;
INSERT INTO upaoi_reader_tenant VALUES('upaoi_test_reader_a','a');
INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('a','r'),('b','r');
SELECT upaoi_append_event('a','r',1,'RECEIVED','{}');
SELECT upaoi_append_event('b','r',1,'RECEIVED','{}');
SET SESSION AUTHORIZATION upaoi_test_reader_a;
DO $$ BEGIN
 IF (SELECT count(*) FROM upaoi_execution_event)<>1 OR EXISTS(SELECT 1 FROM upaoi_execution_event WHERE tenant_id='b') THEN RAISE EXCEPTION 'cross tenant read'; END IF;
 BEGIN INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('a','unauthorized'); RAISE EXCEPTION 'unexpected write';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
 BEGIN SELECT * FROM upaoi_reader_tenant; RAISE EXCEPTION 'mapping exposed';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
END $$;
RESET SESSION AUTHORIZATION;
SET SESSION AUTHORIZATION upaoi_test_reader_unknown;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM upaoi_execution_event) THEN RAISE EXCEPTION 'unknown reader admitted'; END IF;
END $$;
RESET SESSION AUTHORIZATION;
ROLLBACK;