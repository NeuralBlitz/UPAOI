BEGIN;
INSERT INTO public.upaoi_execution_stream(tenant_id,run_id) VALUES('combined','run');
DO $$
DECLARE k text:=repeat('a',64);
BEGIN
 IF public.upaoi_acquire_lease('combined','run','worker-a',60) IS DISTINCT FROM 1 THEN RAISE EXCEPTION 'initial lease'; END IF;
 IF public.upaoi_register_effect('combined','run','worker-a',1,1,k,repeat('b',64)) IS DISTINCT FROM 1 THEN RAISE EXCEPTION 'registration'; END IF;
 IF NOT public.upaoi_renew_lease('combined','run','worker-a',1,60) THEN RAISE EXCEPTION 'renewal'; END IF;
 IF public.upaoi_fenced_effect_transition('combined','run','worker-a',1,2,k,'PENDING','IN_FLIGHT') IS DISTINCT FROM 2 THEN RAISE EXCEPTION 'dispatch transition'; END IF;
 IF NOT public.upaoi_retire_lease('combined','run','worker-a',1) THEN RAISE EXCEPTION 'retirement'; END IF;
 IF public.upaoi_acquire_lease('combined','run','worker-b',60) IS DISTINCT FROM 2 THEN RAISE EXCEPTION 'handover'; END IF;
 BEGIN
 PERFORM public.upaoi_fenced_effect_transition('combined','run','worker-a',1,3,k,'IN_FLIGHT','UNKNOWN');
 RAISE EXCEPTION 'stale owner admitted';
 EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL; END;
 IF public.upaoi_fenced_effect_transition('combined','run','worker-b',2,3,k,'IN_FLIGHT','UNKNOWN') IS DISTINCT FROM 3 THEN RAISE EXCEPTION 'unknown effect'; END IF;
 BEGIN
 PERFORM public.upaoi_fenced_effect_transition('combined','run','worker-b',2,4,k,'UNKNOWN','IN_FLIGHT');
 RAISE EXCEPTION 'unknown redispatched';
 EXCEPTION WHEN invalid_parameter_value THEN NULL; END;
 IF public.upaoi_fenced_effect_transition('combined','run','worker-b',2,4,k,'UNKNOWN','VERIFIED',repeat('c',64)) IS DISTINCT FROM 4 THEN RAISE EXCEPTION 'reconciliation'; END IF;
 IF (SELECT consistent FROM public.upaoi_stream_consistency('combined','run')) IS DISTINCT FROM true THEN RAISE EXCEPTION 'journal inconsistency'; END IF;
 IF (SELECT actual_count FROM public.upaoi_stream_consistency('combined','run')) IS DISTINCT FROM 4 THEN RAISE EXCEPTION 'journal event count'; END IF;
 IF (SELECT state FROM public.upaoi_effect_ledger WHERE tenant_id='combined' AND effect_key=k) IS DISTINCT FROM 'VERIFIED' THEN RAISE EXCEPTION 'terminal state'; END IF;
END $$;
ROLLBACK;
