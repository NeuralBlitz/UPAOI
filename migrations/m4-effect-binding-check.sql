CREATE FUNCTION public.upaoi_effect_binding_check(t text)
RETURNS TABLE(total_effects bigint,bound_effects bigint,unbound_effects bigint)
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
 SELECT count(e.effect_key),count(s.effect_key),count(e.effect_key)-count(s.effect_key)
 FROM public.upaoi_effect_ledger e LEFT JOIN public.upaoi_effect_stream s USING(tenant_id,effect_key)
 WHERE e.tenant_id=t
$$;
REVOKE EXECUTE ON FUNCTION public.upaoi_effect_binding_check(text) FROM PUBLIC;
