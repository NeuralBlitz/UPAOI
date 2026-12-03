ALTER TABLE public.upaoi_worker_lease
 ADD CONSTRAINT upaoi_lease_stream_fk FOREIGN KEY(tenant_id,run_id)
 REFERENCES public.upaoi_execution_stream(tenant_id,run_id);
