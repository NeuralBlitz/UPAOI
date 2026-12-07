-- M4 integration prototype. Apply after journal, fencing and effect ledger.
-- No grants, external dispatch or production authorization are introduced.
CREATE TABLE public.upaoi_effect_stream (
    tenant_id text NOT NULL,
    effect_key text NOT NULL,
    run_id text NOT NULL,
    PRIMARY KEY (tenant_id, effect_key),
    FOREIGN KEY (tenant_id, effect_key) REFERENCES public.upaoi_effect_ledger(tenant_id, effect_key),
    FOREIGN KEY (tenant_id, run_id) REFERENCES public.upaoi_execution_stream(tenant_id, run_id)
);

CREATE FUNCTION public.upaoi_fenced_effect_transition(
    p_tenant text, p_run text, p_worker text, p_generation bigint,
    p_seq bigint, p_key text, p_expected text, p_next text, p_receipt text DEFAULT NULL
) RETURNS bigint LANGUAGE plpgsql SECURITY INVOKER
SET search_path = pg_catalog, public AS $$
BEGIN
    -- Hold the lease row lock for the enclosing transaction; other generations
    -- cannot acquire it until this transaction completes.
    IF NOT public.upaoi_lock_valid_lease(p_tenant,p_run,p_worker,p_generation) THEN
        RAISE EXCEPTION 'stale or missing worker fence' USING ERRCODE='55000';
    END IF;
    PERFORM 1 FROM public.upaoi_effect_stream
      WHERE tenant_id=p_tenant AND effect_key=p_key AND run_id=p_run FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'effect stream binding unavailable' USING ERRCODE='55000';
    END IF;
    IF NOT public.upaoi_transition_effect(p_tenant,p_key,p_expected,p_next,p_receipt) THEN
        RAISE EXCEPTION 'effect state conflict' USING ERRCODE='40001';
    END IF;
    -- Any rejected journal append aborts the effect transition as well.
    RETURN public.upaoi_append_event(p_tenant,p_run,p_seq,'EFFECT_TRANSITION',
        jsonb_build_object('effect_key',p_key,'previous_state',p_expected,
                           'state',p_next,'generation',p_generation));
END;
$$;
