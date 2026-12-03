BEGIN;
INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('t','r'),('t','r2');
INSERT INTO upaoi_effect_ledger(tenant_id,effect_key,payload_digest) VALUES('t',repeat('a',64),repeat('b',64));
INSERT INTO upaoi_effect_stream VALUES('t',repeat('a',64),'r');
DO $$ BEGIN
 BEGIN UPDATE upaoi_effect_ledger SET payload_digest=repeat('c',64); RAISE EXCEPTION 'changed digest';
 EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL; END;
 BEGIN UPDATE upaoi_effect_stream SET run_id='r2'; RAISE EXCEPTION 'changed stream';
 EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL; END;
 IF NOT upaoi_transition_effect('t',repeat('a',64),'PENDING','IN_FLIGHT') THEN RAISE EXCEPTION 'legitimate transition blocked'; END IF;
END $$;
ROLLBACK;