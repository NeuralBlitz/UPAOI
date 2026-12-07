import os,psycopg
from nb_orchestrator.m4_pg_transition import transition
with psycopg.connect(os.environ["TEST_DSN"]) as c:
    c.execute("INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES ('a','r')")
    c.execute("SELECT upaoi_acquire_lease('a','r','w',60)")
    c.execute("SELECT upaoi_register_effect('a','r','w',1,1,%s,%s)",("a"*64,"b"*64))
    args=dict(tenant="a",run="r",worker="w",generation=1,seq=2,key="a"*64,prior="PENDING",next_state="IN_FLIGHT")
    assert transition(c,**args)==2
    try:
        with c.transaction():
            transition(c,**{**args,"worker":"wrong","seq":3,"prior":"IN_FLIGHT","next_state":"UNKNOWN"})
    except psycopg.errors.ObjectNotInPrerequisiteState:
        pass
    else:
        raise AssertionError("stale worker accepted")
    assert c.execute("SELECT next_seq FROM upaoi_execution_stream").fetchone()==(3,)
    c.rollback()
