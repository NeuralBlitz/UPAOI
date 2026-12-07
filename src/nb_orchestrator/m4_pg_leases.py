"""Trusted internal lease operations; no automatic expiry recovery."""
def _call(conn,sql,args):
    if getattr(conn,"autocommit",True):
        raise ValueError("transaction required")
    with conn.cursor() as cur:
        cur.execute(sql,args)
        row=cur.fetchone()
        if row is None or len(row)!=1:
            raise RuntimeError("invalid lease result")
        return row[0]
def acquire(conn,tenant,run,worker,ttl):
    if type(ttl) is not int or not 1<=ttl<=300:
        raise ValueError("invalid lease TTL")
    value=_call(conn,"SELECT public.upaoi_acquire_lease(%s,%s,%s,%s)",(tenant,run,worker,ttl))
    if value is not None and (type(value) is not int or value<=0):
        raise RuntimeError("invalid lease generation")
    return value
def retire(conn,tenant,run,worker,generation):
    if type(generation) is not int or generation<=0:
        raise ValueError("invalid lease generation")
    value=_call(conn,"SELECT public.upaoi_retire_lease(%s,%s,%s,%s)",(tenant,run,worker,generation))
    if type(value) is not bool:
        raise RuntimeError("invalid retirement result")
    return value
