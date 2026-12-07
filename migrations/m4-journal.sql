-- M4 prototype. Apply with an independently controlled migration owner.
-- Writer permissions and connection authentication are external prerequisites.
CREATE TABLE upaoi_execution_stream (
    tenant_id text NOT NULL CHECK (length(tenant_id) BETWEEN 1 AND 200),
    run_id text NOT NULL CHECK (length(run_id) BETWEEN 1 AND 200),
    next_seq bigint NOT NULL DEFAULT 1 CHECK (next_seq > 0),
    PRIMARY KEY (tenant_id, run_id)
);
CREATE TABLE upaoi_execution_event (
    tenant_id text NOT NULL,
    run_id text NOT NULL,
    seq bigint NOT NULL CHECK (seq > 0),
    event_type text NOT NULL CHECK (event_type ~ '^[A-Z][A-Z0-9_]{0,63}$'),
    payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object' AND octet_length(payload::text) <= 65536),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, run_id, seq),
    FOREIGN KEY (tenant_id, run_id) REFERENCES upaoi_execution_stream(tenant_id, run_id)
);

-- Compare expected next sequence and append atomically; failed INSERT rolls
-- back the counter update. No caller-controlled search_path resolution.
CREATE FUNCTION upaoi_append_event(p_tenant text, p_run text, p_expected bigint,
                                  p_type text, p_payload jsonb)
RETURNS bigint LANGUAGE plpgsql SECURITY INVOKER
SET search_path = pg_catalog, public AS $$
DECLARE allocated bigint;
BEGIN
    UPDATE public.upaoi_execution_stream SET next_seq = next_seq + 1
     WHERE tenant_id = p_tenant AND run_id = p_run AND next_seq = p_expected
     RETURNING next_seq - 1 INTO allocated;
    IF NOT FOUND THEN RAISE EXCEPTION 'sequence conflict' USING ERRCODE = '40001'; END IF;
    INSERT INTO public.upaoi_execution_event(tenant_id, run_id, seq, event_type, payload)
      VALUES (p_tenant, p_run, allocated, p_type, p_payload);
    RETURN allocated;
END;
$$;
