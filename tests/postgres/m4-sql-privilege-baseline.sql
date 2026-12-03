BEGIN;
CREATE ROLE upaoi_test_untrusted NOLOGIN;
SET LOCAL ROLE upaoi_test_untrusted;
DO $$ BEGIN
 IF has_function_privilege(current_user,'public.upaoi_append_event(text,text,bigint,text,jsonb)','EXECUTE') THEN RAISE EXCEPTION 'public execute remains'; END IF;
 IF has_function_privilege(current_user,'public.upaoi_fenced_effect_transition(text,text,text,bigint,bigint,text,text,text,text)','EXECUTE') THEN RAISE EXCEPTION 'public fenced execute remains'; END IF;
 IF has_table_privilege(current_user,'public.upaoi_execution_event','INSERT') THEN RAISE EXCEPTION 'table write remains'; END IF;
 BEGIN
 PERFORM public.upaoi_acquire_lease('t','r','w',60);
 RAISE EXCEPTION 'unauthorized lease';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
END $$;
RESET ROLE;
ROLLBACK;