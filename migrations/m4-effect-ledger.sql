-- M4 prototype; no external actions are executed by this migration.
CREATE TABLE upaoi_effect_ledger (
    tenant_id text NOT NULL CHECK (length(tenant_id) BETWEEN 1 AND 200),
    effect_key text NOT NULL CHECK (effect_key ~ '^[0-9a-f]{64}$'),
    payload_digest text NOT NULL CHECK (payload_digest ~ '^[0-9a-f]{64}$'),
    state text NOT NULL DEFAULT 'PENDING' CHECK (state IN ('PENDING','IN_FLIGHT','UNKNOWN','VERIFIED','ABANDONED')),
    receipt_digest text CHECK (receipt_digest ~ '^[0-9a-f]{64}$'),
    PRIMARY KEY (tenant_id,effect_key),
    CHECK ((state='VERIFIED') = (receipt_digest IS NOT NULL))
);
CREATE FUNCTION upaoi_transition_effect(p_tenant text,p_key text,p_expected text,
                                        p_next text,p_receipt text DEFAULT NULL)
RETURNS boolean LANGUAGE plpgsql SECURITY INVOKER
SET search_path = pg_catalog, public AS $$
BEGIN
    IF NOT coalesce((p_expected='PENDING' AND p_next IN ('IN_FLIGHT','ABANDONED'))
                 OR (p_expected='IN_FLIGHT' AND p_next IN ('UNKNOWN','VERIFIED'))
                 OR (p_expected='UNKNOWN' AND p_next IN ('VERIFIED','ABANDONED')),false) THEN
        RAISE EXCEPTION 'invalid effect transition' USING ERRCODE='22023';
    END IF;
    UPDATE public.upaoi_effect_ledger SET state=p_next,receipt_digest=p_receipt
     WHERE tenant_id=p_tenant AND effect_key=p_key AND state=p_expected;
    RETURN FOUND;
END;
$$;
