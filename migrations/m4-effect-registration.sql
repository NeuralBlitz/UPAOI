CREATE FUNCTION public.upaoi_register_effect(t text,r text,w text,g bigint,s bigint,k text,d text)
RETURNS bigint LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog,public AS $$
BEGIN
 IF NOT public.upaoi_lock_valid_lease(t,r,w,g) THEN RAISE EXCEPTION 'invalid fence' USING ERRCODE='55000'; END IF;
 INSERT INTO public.upaoi_effect_ledger(tenant_id,effect_key,payload_digest) VALUES(t,k,d);
 INSERT INTO public.upaoi_effect_stream(tenant_id,effect_key,run_id) VALUES(t,k,r);
 RETURN public.upaoi_append_event(t,r,s,'EFFECT_REGISTERED',jsonb_build_object('effect_key',k,'payload_digest',d,'generation',g));
END $$;
