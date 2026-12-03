BEGIN;
INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('a','r');
INSERT INTO upaoi_effect_ledger(tenant_id,effect_key,payload_digest) VALUES('a',repeat('a',64),repeat('d',64)),('a',repeat('b',64),repeat('d',64)),('b',repeat('a',64),repeat('d',64));
INSERT INTO upaoi_effect_stream VALUES('a',repeat('a',64),'r');
DO $$ BEGIN
 IF (SELECT unbound_effects FROM upaoi_effect_binding_check('a')) IS DISTINCT FROM 1::bigint THEN RAISE EXCEPTION 'missing binding'; END IF;
 IF (SELECT total_effects FROM upaoi_effect_binding_check('a')) IS DISTINCT FROM 2::bigint THEN RAISE EXCEPTION 'tenant count'; END IF;
END $$;
ROLLBACK;