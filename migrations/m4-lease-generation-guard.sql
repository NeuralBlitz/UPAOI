CREATE FUNCTION public.upaoi_protect_lease_generation()
RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$
BEGIN
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'lease row deletion prohibited' USING ERRCODE='55000'; END IF;
 IF (NEW.tenant_id,NEW.run_id) IS DISTINCT FROM (OLD.tenant_id,OLD.run_id)
 OR NEW.generation<OLD.generation
 OR (NEW.worker_id IS DISTINCT FROM OLD.worker_id AND NEW.generation<=OLD.generation)
 THEN RAISE EXCEPTION 'lease generation rollback' USING ERRCODE='55000'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER upaoi_lease_generation_guard BEFORE UPDATE OR DELETE ON public.upaoi_worker_lease
FOR EACH ROW EXECUTE FUNCTION public.upaoi_protect_lease_generation();
