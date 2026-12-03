import os,psycopg
from nb_orchestrator.m4_pg_leases import acquire,retire
with psycopg.connect(os.environ["TEST_DSN"]) as c:
    assert acquire(c,"t","r","a",60)==1
    assert acquire(c,"t","r","b",60) is None
    assert retire(c,"t","r","a",1) is True
    assert acquire(c,"t","r","b",60)==2
    assert retire(c,"t","r","a",1) is False
    c.rollback()
