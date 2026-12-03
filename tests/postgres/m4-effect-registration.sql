BEGIN;
INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('t','r');
DO $$ DECLARE k text:=repeat('a',64); BEGIN
 PERFORM upaoi_acquire_lease('t','r','w',60);
 BEGIN
 PERFORM upaoi_register_effect('t','r','w',1,2,k,repeat('b',64));
 RAISE EXCEPTION 'sequence accepted';
 EXCEPTION WHEN serialization_failure THEN NULL; END;
 IF EXISTS(SELECT 1 FROM upaoi_effect_ledger) THEN RAISE EXCEPTION 'partial registration'; END IF;
 IF upaoi_register_effect('t','r','w',1,1,k,repeat('b',64)) <> 1 THEN RAISE EXCEPTION 'register'; END IF;
 BEGIN
 PERFORM upaoi_register_effect('t','r','w',1,2,k,repeat('c',64));
 RAISE EXCEPTION 'duplicate accepted';
 EXCEPTION WHEN unique_violation THEN NULL; END;
 IF (SELECT payload_digest FROM upaoi_effect_ledger WHERE effect_key=k) <> repeat('b',64) THEN RAISE EXCEPTION 'binding changed'; END IF;
END $$;
ROLLBACK;
