CREATE FUNCTION public.upaoi_append_lifecycle(t text,r text,w text,g bigint,s bigint,kind text)
RETURNS bigint LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog,public AS $$
DECLARE prior text;
BEGIN
 IF NOT public.upaoi_lock_valid_lease(t,r,w,g) THEN RAISE EXCEPTION 'invalid fence' USING ERRCODE='55000'; END IF;
 SELECT event_type INTO prior FROM public.upaoi_execution_event
 WHERE tenant_id=t AND run_id=r AND event_type IN ('RECEIVED','RUNNING','BLOCKED','FAILED','COMPLETED')
 ORDER BY seq DESC LIMIT 1;
 IF NOT coalesce((prior IS NULL AND kind='RECEIVED') OR
 (prior='RECEIVED' AND kind IN ('RUNNING','BLOCKED','FAILED')) OR
 (prior='RUNNING' AND kind IN ('COMPLETED','BLOCKED','FAILED')),false)
 THEN RAISE EXCEPTION 'invalid lifecycle transition' USING ERRCODE='22023'; END IF;
 RETURN public.upaoi_append_event(t,r,s,kind,jsonb_build_object('generation',g));
END $$;
