CREATE INDEX upaoi_effect_unresolved_idx ON public.upaoi_effect_ledger(tenant_id,effect_key)
WHERE state IN ('IN_FLIGHT','UNKNOWN');
CREATE FUNCTION public.upaoi_unresolved_effects(t text,after_key text,page_size integer)
RETURNS TABLE(effect_key text,run_id text,state text,payload_digest text)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
BEGIN
 IF after_key IS NULL OR (after_key<>'' AND after_key !~ '^[0-9a-f]{64}$') OR page_size IS NULL OR page_size NOT BETWEEN 1 AND 1000 THEN
 RAISE EXCEPTION 'invalid queue bounds' USING ERRCODE='22023'; END IF;
 RETURN QUERY SELECT e.effect_key,s.run_id,e.state,e.payload_digest
 FROM public.upaoi_effect_ledger e JOIN public.upaoi_effect_stream s USING(tenant_id,effect_key)
 WHERE e.tenant_id=t AND e.effect_key>after_key AND e.state IN ('IN_FLIGHT','UNKNOWN')
 ORDER BY e.effect_key LIMIT page_size;
END $$;
REVOKE EXECUTE ON FUNCTION public.upaoi_unresolved_effects(text,text,integer) FROM PUBLIC;
