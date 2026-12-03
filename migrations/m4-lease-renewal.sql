CREATE FUNCTION public.upaoi_renew_lease(t text,r text,w text,g bigint,ttl integer)
RETURNS boolean LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog,public AS $$
BEGIN
 IF ttl IS NULL OR ttl NOT BETWEEN 1 AND 300 THEN RAISE EXCEPTION 'invalid TTL' USING ERRCODE='22023'; END IF;
 IF NOT public.upaoi_lock_valid_lease(t,r,w,g) THEN RETURN false; END IF;
 UPDATE public.upaoi_worker_lease SET expires_at=clock_timestamp()+make_interval(secs=>ttl)
 WHERE tenant_id=t AND run_id=r AND worker_id=w AND generation=g AND expires_at>clock_timestamp();
 RETURN FOUND;
END $$;
CREATE FUNCTION public.upaoi_retire_lease(t text,r text,w text,g bigint)
RETURNS boolean LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog,public AS $$
BEGIN
 IF NOT public.upaoi_lock_valid_lease(t,r,w,g) THEN RETURN false; END IF;
 UPDATE public.upaoi_worker_lease SET expires_at=clock_timestamp()
 WHERE tenant_id=t AND run_id=r AND worker_id=w AND generation=g;
 RETURN FOUND;
END $$;
