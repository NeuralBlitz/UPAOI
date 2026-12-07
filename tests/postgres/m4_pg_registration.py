from nb_orchestrator.m4_pg_registration import register_effect
import psycopg,os
with psycopg.connect(os.environ["TEST_DSN"]) as c:
    c.execute("INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES ('a','r')")
    c.execute("SELECT upaoi_acquire_lease('a','r','w',60)")
    assert register_effect(c,tenant="a",run="r",worker="w",generation=1,seq=1,key="a"*64,digest="b"*64)==1
    assert c.execute("SELECT count(*) FROM upaoi_effect_stream").fetchone()==(1,)
    c.rollback()
    assert c.execute("SELECT count(*) FROM upaoi_effect_stream").fetchone()==(0,)
