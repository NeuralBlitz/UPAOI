-- Disposable prototype; the migration owner is a trusted administrator.
CREATE ROLE upaoi_m4_reader NOLOGIN;
CREATE TABLE public.upaoi_reader_tenant (
 login_role name PRIMARY KEY, tenant_id text NOT NULL CHECK(length(tenant_id) BETWEEN 1 AND 200)
);
REVOKE ALL ON public.upaoi_reader_tenant FROM PUBLIC;
CREATE FUNCTION public.upaoi_reader_tenant_id()
RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
 SELECT tenant_id FROM public.upaoi_reader_tenant WHERE login_role=session_user
$$;
REVOKE ALL ON FUNCTION public.upaoi_reader_tenant_id() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.upaoi_reader_tenant_id() TO upaoi_m4_reader;
ALTER TABLE public.upaoi_execution_stream ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.upaoi_execution_event ENABLE ROW LEVEL SECURITY;
CREATE POLICY upaoi_stream_reader ON public.upaoi_execution_stream FOR SELECT TO upaoi_m4_reader
 USING (tenant_id=public.upaoi_reader_tenant_id());
CREATE POLICY upaoi_event_reader ON public.upaoi_execution_event FOR SELECT TO upaoi_m4_reader
 USING (tenant_id=public.upaoi_reader_tenant_id());
GRANT SELECT ON public.upaoi_execution_stream,public.upaoi_execution_event TO upaoi_m4_reader;
