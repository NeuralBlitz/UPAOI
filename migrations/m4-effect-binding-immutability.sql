CREATE FUNCTION public.upaoi_protect_effect_binding()
RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$
BEGIN
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'effect deletion prohibited' USING ERRCODE='55000'; END IF;
 IF TG_TABLE_NAME='upaoi_effect_stream' THEN
  RAISE EXCEPTION 'effect stream binding immutable' USING ERRCODE='55000';
 END IF;
 IF (NEW.tenant_id,NEW.effect_key,NEW.payload_digest) IS DISTINCT FROM (OLD.tenant_id,OLD.effect_key,OLD.payload_digest) THEN
  RAISE EXCEPTION 'effect identity immutable' USING ERRCODE='55000';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER upaoi_effect_identity_guard BEFORE UPDATE OR DELETE ON public.upaoi_effect_ledger
FOR EACH ROW EXECUTE FUNCTION public.upaoi_protect_effect_binding();
CREATE TRIGGER upaoi_effect_stream_guard BEFORE UPDATE OR DELETE ON public.upaoi_effect_stream
FOR EACH ROW EXECUTE FUNCTION public.upaoi_protect_effect_binding();
