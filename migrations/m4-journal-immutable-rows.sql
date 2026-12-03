CREATE FUNCTION public.upaoi_reject_event_mutation()
RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$
BEGIN
 RAISE EXCEPTION 'journal event mutation prohibited' USING ERRCODE='55000';
END $$;
CREATE TRIGGER upaoi_event_no_mutation BEFORE UPDATE OR DELETE ON public.upaoi_execution_event
FOR EACH ROW EXECUTE FUNCTION public.upaoi_reject_event_mutation();
CREATE TRIGGER upaoi_event_no_truncate BEFORE TRUNCATE ON public.upaoi_execution_event
FOR EACH STATEMENT EXECUTE FUNCTION public.upaoi_reject_event_mutation();
