CREATE FUNCTION public.upaoi_effect_terminal_guard()
RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$
BEGIN
 IF OLD.state IN ('VERIFIED','ABANDONED') AND (NEW.state,NEW.receipt_digest) IS DISTINCT FROM (OLD.state,OLD.receipt_digest) THEN
 RAISE EXCEPTION 'terminal effect immutable' USING ERRCODE='55000';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER upaoi_effect_terminal_guard BEFORE UPDATE ON public.upaoi_effect_ledger
FOR EACH ROW EXECUTE FUNCTION public.upaoi_effect_terminal_guard();
