BEGIN;
INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES('t','r');
DO $$ BEGIN
 PERFORM upaoi_acquire_lease('t','r','w',60);
 BEGIN
 PERFORM upaoi_append_lifecycle('t','r','w',1,1,'COMPLETED');
 RAISE EXCEPTION 'invalid initial state';
 EXCEPTION WHEN invalid_parameter_value THEN NULL; END;
 PERFORM upaoi_append_lifecycle('t','r','w',1,1,'RECEIVED');
 PERFORM upaoi_append_lifecycle('t','r','w',1,2,'RUNNING');
 PERFORM upaoi_append_lifecycle('t','r','w',1,3,'COMPLETED');
 BEGIN
 PERFORM upaoi_append_lifecycle('t','r','w',1,4,'RUNNING');
 RAISE EXCEPTION 'terminal reopen';
 EXCEPTION WHEN invalid_parameter_value THEN NULL; END;
END $$;
ROLLBACK;
