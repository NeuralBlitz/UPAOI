-- M4 prototype, standalone worker lease contract.
CREATE TABLE upaoi_worker_lease (
    tenant_id text NOT NULL CHECK (length(tenant_id) BETWEEN 1 AND 200),
    run_id text NOT NULL CHECK (length(run_id) BETWEEN 1 AND 200),
    worker_id text NOT NULL CHECK (length(worker_id) BETWEEN 1 AND 200),
    generation bigint NOT NULL CHECK (generation > 0),
    expires_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, run_id)
);
CREATE FUNCTION upaoi_acquire_lease(p_tenant text,p_run text,p_worker text,p_seconds integer)
RETURNS bigint LANGUAGE plpgsql SECURITY INVOKER
SET search_path = pg_catalog, public AS $$
DECLARE allocated bigint;
BEGIN
    IF p_seconds IS NULL OR p_seconds < 1 OR p_seconds > 300 THEN
        RAISE EXCEPTION 'invalid lease TTL' USING ERRCODE = '22023';
    END IF;
    INSERT INTO public.upaoi_worker_lease AS l(tenant_id,run_id,worker_id,generation,expires_at)
    VALUES(p_tenant,p_run,p_worker,1,clock_timestamp()+make_interval(secs=>p_seconds))
    ON CONFLICT(tenant_id,run_id) DO UPDATE SET
        worker_id=EXCLUDED.worker_id, generation=l.generation+1,
        expires_at=clock_timestamp()+make_interval(secs=>p_seconds)
    WHERE l.expires_at <= clock_timestamp()
    RETURNING generation INTO allocated;
    RETURN allocated; -- NULL means still held; never delete the row to release.
END;
$$;
CREATE FUNCTION upaoi_lock_valid_lease(p_tenant text,p_run text,p_worker text,p_generation bigint)
RETURNS boolean LANGUAGE plpgsql SECURITY INVOKER
SET search_path = pg_catalog, public AS $$
BEGIN
    PERFORM 1 FROM public.upaoi_worker_lease
     WHERE tenant_id=p_tenant AND run_id=p_run AND worker_id=p_worker
       AND generation=p_generation AND expires_at > clock_timestamp()
     FOR UPDATE;
    RETURN FOUND;
END;
$$;
