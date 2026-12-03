BEGIN;
CREATE ROLE upaoi_test_worker NOLOGIN IN ROLE upaoi_m4_effect_worker;
INSERT INTO upaoi_effect_worker_identity VALUES('upaoi_test_worker','a','worker');
INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('a','r'),('b','r');
INSERT INTO upaoi_effect_ledger(tenant_id,effect_key,payload_digest) VALUES('a',repeat('a',64),repeat('b',64)),('b',repeat('a',64),repeat('b',64));
INSERT INTO upaoi_effect_stream VALUES('a',repeat('a',64),'r'),('b',repeat('a',64),'r');
SELECT upaoi_acquire_lease('a','r','worker',60);
SET SESSION AUTHORIZATION upaoi_test_worker;
DO $$ BEGIN
 IF public.upaoi_worker_transition('r',1,1,repeat('a',64),'PENDING','IN_FLIGHT')<>1 THEN RAISE EXCEPTION 'worker failed'; END IF;
 BEGIN PERFORM public.upaoi_worker_transition('r',1,2,repeat('a',64),'IN_FLIGHT','VERIFIED',repeat('c',64)); RAISE EXCEPTION 'self verification';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
 BEGIN PERFORM public.upaoi_transition_effect('b',repeat('a',64),'PENDING','IN_FLIGHT'); RAISE EXCEPTION 'raw transition';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
END $$;
RESET SESSION AUTHORIZATION;
DO $$ BEGIN
 IF (SELECT state FROM upaoi_effect_ledger WHERE tenant_id='b') <> 'PENDING' THEN RAISE EXCEPTION 'foreign effect changed'; END IF;
END $$;
ROLLBACK;