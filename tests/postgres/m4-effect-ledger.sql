BEGIN;
INSERT INTO upaoi_effect_ledger(tenant_id,effect_key,payload_digest)
VALUES('a',repeat('a',64),repeat('b',64));
DO $$
BEGIN
    IF NOT upaoi_transition_effect('a',repeat('a',64),'PENDING','IN_FLIGHT') THEN RAISE EXCEPTION 'not dispatched'; END IF;
    IF upaoi_transition_effect('a',repeat('a',64),'PENDING','IN_FLIGHT') THEN RAISE EXCEPTION 'duplicate dispatch'; END IF;
    IF NOT upaoi_transition_effect('a',repeat('a',64),'IN_FLIGHT','UNKNOWN') THEN RAISE EXCEPTION 'no unknown'; END IF;
    BEGIN
        PERFORM upaoi_transition_effect('a',repeat('a',64),'UNKNOWN','IN_FLIGHT');
        RAISE EXCEPTION 'unsafe retry';
    EXCEPTION WHEN invalid_parameter_value THEN NULL;
    END;
    BEGIN
        PERFORM upaoi_transition_effect('a',repeat('a',64),'UNKNOWN','VERIFIED');
        RAISE EXCEPTION 'missing receipt accepted';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    IF NOT upaoi_transition_effect('a',repeat('a',64),'UNKNOWN','VERIFIED',repeat('c',64)) THEN RAISE EXCEPTION 'no receipt'; END IF;
END $$;
ROLLBACK;
