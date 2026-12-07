CREATE FUNCTION public.upaoi_lease_diagnostics(t text)
RETURNS TABLE(total_leases bigint,expired_leases bigint,max_generation bigint)
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
 SELECT count(*),count(*) FILTER(WHERE expires_at<=statement_timestamp()),coalesce(max(generation),0)
 FROM public.upaoi_worker_lease WHERE tenant_id=t
$$;
REVOKE EXECUTE ON FUNCTION public.upaoi_lease_diagnostics(text) FROM PUBLIC;
