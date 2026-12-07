CREATE FUNCTION public.upaoi_stream_consistency(t text,r text)
RETURNS TABLE(expected_count bigint,actual_count bigint,consistent boolean)
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
 SELECT s.next_seq-1,count(e.seq),
   (count(e.seq)=s.next_seq-1 AND coalesce(min(e.seq),1)=1
    AND coalesce(max(e.seq),0)=s.next_seq-1)
 FROM public.upaoi_execution_stream s LEFT JOIN public.upaoi_execution_event e
 ON s.tenant_id=e.tenant_id AND s.run_id=e.run_id
 WHERE s.tenant_id=t AND s.run_id=r GROUP BY s.next_seq;
$$;
