-- Prototype baseline, migration owner must remain trusted.
REVOKE ALL ON TABLE public.upaoi_execution_stream,public.upaoi_execution_event,
 public.upaoi_worker_lease,public.upaoi_effect_ledger,public.upaoi_effect_stream FROM PUBLIC;
REVOKE EXECUTE ON FUNCTION public.upaoi_append_event(text,text,bigint,text,jsonb),
 public.upaoi_acquire_lease(text,text,text,integer),
 public.upaoi_lock_valid_lease(text,text,text,bigint),
 public.upaoi_transition_effect(text,text,text,text,text),
 public.upaoi_fenced_effect_transition(text,text,text,bigint,bigint,text,text,text,text) FROM PUBLIC;
