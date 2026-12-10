BEGIN;
INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('a','r'),('b','r');
INSERT INTO upaoi_effect_ledger(tenant_id,effect_key,payload_digest,state) VALUES
 ('a',repeat('a',64),repeat('d',64),'UNKNOWN'),('a',repeat('b',64),repeat('d',64),'PENDING'),('b',repeat('a',64),repeat('d',64),'UNKNOWN');
INSERT INTO upaoi_effect_stream VALUES('a',repeat('a',64),'r'),('a',repeat('b',64),'r'),('b',repeat('a',64),'r');
DO $$ BEGIN
 IF (SELECT count(*) FROM upaoi_unresolved_effects('a','',10))<>1 THEN RAISE EXCEPTION 'queue isolation'; END IF;
 IF EXISTS(SELECT 1 FROM upaoi_unresolved_effects('a',repeat('a',64),10)) THEN RAISE EXCEPTION 'cursor'; END IF;
END $$;
ROLLBACK;