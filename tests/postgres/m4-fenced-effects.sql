BEGIN;
INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES ('t','r'),('t','other'),('u','r');
INSERT INTO upaoi_effect_ledger(tenant_id,effect_key,payload_digest)
VALUES ('t',repeat('a',64),repeat('b',64));
INSERT INTO upaoi_effect_stream(tenant_id,effect_key,run_id)
VALUES ('t',repeat('a',64),'r');
DO $$
DECLARE k text := repeat('a',64);
BEGIN
    PERFORM upaoi_acquire_lease('t','r','w1',60);
    PERFORM upaoi_acquire_lease('t','other','w1',60);
    PERFORM upaoi_acquire_lease('u','r','w1',60);
    BEGIN
        PERFORM upaoi_fenced_effect_transition('t','other','w1',1,1,k,'PENDING','IN_FLIGHT');
        RAISE EXCEPTION 'wrong run accepted';
    EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL;
    END;
    BEGIN
        PERFORM upaoi_fenced_effect_transition('u','r','w1',1,1,k,'PENDING','IN_FLIGHT');
        RAISE EXCEPTION 'foreign tenant accepted';
    EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL;
    END;
    IF upaoi_fenced_effect_transition('t','r','w1',1,1,k,'PENDING','IN_FLIGHT') <> 1 THEN
        RAISE EXCEPTION 'initial transition failed';
    END IF;
    BEGIN
        PERFORM upaoi_fenced_effect_transition('t','r','w1',1,1,k,'IN_FLIGHT','UNKNOWN');
        RAISE EXCEPTION 'stale journal sequence accepted';
    EXCEPTION WHEN serialization_failure THEN NULL;
    END;
    IF (SELECT state FROM upaoi_effect_ledger WHERE tenant_id='t' AND effect_key=k) <> 'IN_FLIGHT' THEN
        RAISE EXCEPTION 'partial commit';
    END IF;
    UPDATE upaoi_worker_lease SET expires_at=clock_timestamp()-interval '1 second'
        WHERE tenant_id='t' AND run_id='r';
    IF upaoi_acquire_lease('t','r','w2',60) IS DISTINCT FROM 2 THEN
        RAISE EXCEPTION 'generation not advanced';
    END IF;
    BEGIN
        PERFORM upaoi_fenced_effect_transition('t','r','w1',1,2,k,'IN_FLIGHT','UNKNOWN');
        RAISE EXCEPTION 'stale worker accepted';
    EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL;
    END;
    IF upaoi_fenced_effect_transition('t','r','w2',2,2,k,'IN_FLIGHT','UNKNOWN') <> 2 THEN
        RAISE EXCEPTION 'reconciliation failed';
    END IF;
    BEGIN
        PERFORM upaoi_fenced_effect_transition('t','r','w2',2,3,k,'UNKNOWN','IN_FLIGHT');
        RAISE EXCEPTION 'blind retry accepted';
    EXCEPTION WHEN invalid_parameter_value THEN NULL;
    END;
    IF upaoi_fenced_effect_transition('t','r','w2',2,3,k,'UNKNOWN','VERIFIED',repeat('c',64)) <> 3 THEN
        RAISE EXCEPTION 'verified transition failed';
    END IF;
    IF (SELECT count(*) FROM upaoi_execution_event) <> 3 THEN RAISE EXCEPTION 'event count'; END IF;
    IF (SELECT next_seq FROM upaoi_execution_stream WHERE tenant_id='t' AND run_id='r') <> 4 THEN
        RAISE EXCEPTION 'sequence gap';
    END IF;
END $$;
ROLLBACK;
