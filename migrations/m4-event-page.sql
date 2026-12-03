CREATE FUNCTION public.upaoi_event_page(t text,r text,after_seq bigint,page_size integer)
RETURNS TABLE(seq bigint,event_type text,payload jsonb,recorded_at timestamptz)
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
BEGIN
 IF after_seq IS NULL OR after_seq<0 OR page_size IS NULL OR page_size NOT BETWEEN 1 AND 1000 THEN
 RAISE EXCEPTION 'invalid pagination bounds' USING ERRCODE='22023'; END IF;
 RETURN QUERY SELECT e.seq,e.event_type,e.payload,e.recorded_at
 FROM public.upaoi_execution_event e WHERE e.tenant_id=t AND e.run_id=r AND e.seq>after_seq ORDER BY e.seq LIMIT page_size;
END $$;
REVOKE EXECUTE ON FUNCTION public.upaoi_event_page(text,text,bigint,integer) FROM PUBLIC;
