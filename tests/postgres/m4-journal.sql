BEGIN;
INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES ('a','r'),('b','r');
DO $$
BEGIN
    IF upaoi_append_event('a','r',1,'RECEIVED','{}') <> 1 THEN RAISE EXCEPTION 'bad seq'; END IF;
    BEGIN
        PERFORM upaoi_append_event('a','r',1,'RUNNING','{}');
        RAISE EXCEPTION 'stale sequence accepted';
    EXCEPTION WHEN serialization_failure THEN NULL;
    END;
    BEGIN
        PERFORM upaoi_append_event('a','r',2,'INVALID','[]');
        RAISE EXCEPTION 'invalid payload accepted';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    IF upaoi_append_event('a','r',2,'RUNNING','{}') <> 2 THEN RAISE EXCEPTION 'gap'; END IF;
    IF upaoi_append_event('b','r',1,'RECEIVED','{}') <> 1 THEN RAISE EXCEPTION 'tenant collision'; END IF;
    IF (SELECT count(*) FROM upaoi_execution_event) <> 3 THEN RAISE EXCEPTION 'bad count'; END IF;
END $$;
ROLLBACK;
