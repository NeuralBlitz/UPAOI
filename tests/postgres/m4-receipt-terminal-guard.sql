BEGIN;
INSERT INTO upaoi_effect_ledger(tenant_id,effect_key,payload_digest) VALUES('a',repeat('a',64),repeat('b',64));
DO $$ BEGIN
 PERFORM upaoi_transition_effect('a',repeat('a',64),'PENDING','IN_FLIGHT');
 PERFORM upaoi_transition_effect('a',repeat('a',64),'IN_FLIGHT','VERIFIED',repeat('c',64));
 BEGIN UPDATE upaoi_effect_ledger SET state='PENDING',receipt_digest=NULL; RAISE EXCEPTION 'terminal reopened';
 EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL; END;
 BEGIN UPDATE upaoi_effect_ledger SET receipt_digest=repeat('d',64); RAISE EXCEPTION 'receipt replaced';
 EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL; END;
END $$;
ROLLBACK;