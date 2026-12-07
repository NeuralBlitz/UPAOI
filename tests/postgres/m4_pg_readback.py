import os,psycopg
from nb_orchestrator.m4_pg_readback import read_events
with psycopg.connect(os.environ["TEST_DSN"]) as c:
    c.execute("INSERT INTO upaoi_execution_stream(tenant_id,run_id) VALUES ('a','r'),('b','r')")
    c.execute("SELECT upaoi_append_event('a','r',1,'RECEIVED','{}')")
    c.execute("SELECT upaoi_append_event('a','r',2,'RUNNING','{}')")
    c.execute("SELECT upaoi_append_event('b','r',1,'RECEIVED','{}')")
    assert read_events(c,tenant="a",run="r",limit=1)==[{"seq":1,"event_type":"RECEIVED","payload":{}}]
    assert read_events(c,tenant="a",run="r",after=1)[0]["seq"]==2
    assert read_events(c,tenant="a",run="other")==[]
    c.rollback()
