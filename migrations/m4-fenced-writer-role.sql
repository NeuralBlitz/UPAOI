-- Disposable prototype. SECURITY DEFINER owner must be independently controlled.
CREATE ROLE upaoi_m4_effect_worker NOLOGIN;
CREATE TABLE public.upaoi_effect_worker_identity (
 login_role name PRIMARY KEY, tenant_id text NOT NULL, worker_id text NOT NULL,
 UNIQUE(tenant_id,worker_id)
);
REVOKE ALL ON public.upaoi_effect_worker_identity FROM PUBLIC;
CREATE FUNCTION public.upaoi_worker_transition(r text,g bigint,s bigint,k text,prior text,next text,receipt text DEFAULT NULL)
RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
DECLARE t text; w text;
BEGIN
 SELECT tenant_id,worker_id INTO t,w FROM public.upaoi_effect_worker_identity WHERE login_role=session_user;
 IF NOT FOUND THEN RAISE EXCEPTION 'worker identity not authorized' USING ERRCODE='42501'; END IF;
 -- This worker interface cannot assert verified receipts. That requires a separate reviewer.
 IF next='VERIFIED' OR receipt IS NOT NULL THEN RAISE EXCEPTION 'independent receipt required' USING ERRCODE='42501'; END IF;
 RETURN public.upaoi_fenced_effect_transition(t,r,w,g,s,k,prior,next,NULL);
END $$;
REVOKE ALL ON FUNCTION public.upaoi_worker_transition(text,bigint,bigint,text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.upaoi_worker_transition(text,bigint,bigint,text,text,text,text) TO upaoi_m4_effect_worker;
REVOKE EXECUTE ON FUNCTION public.upaoi_fenced_effect_transition(text,text,text,bigint,bigint,text,text,text,text),
 public.upaoi_transition_effect(text,text,text,text,text),
 public.upaoi_append_event(text,text,bigint,text,jsonb),
 public.upaoi_acquire_lease(text,text,text,integer),
 public.upaoi_lock_valid_lease(text,text,text,bigint) FROM PUBLIC;
