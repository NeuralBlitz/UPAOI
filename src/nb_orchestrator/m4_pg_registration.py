"""Trusted internal transactional effect registration; caller owns transaction."""
import re
def register_effect(conn,*,tenant,run,worker,generation,seq,key,digest):
    if getattr(conn,"autocommit",True):
        raise ValueError("transaction required")
    if any(type(x) is not int or not 1<=x<2**63 for x in (generation,seq)):
        raise ValueError("invalid generation or sequence")
    if any(type(x) is not str or not re.fullmatch(r"[0-9a-f]{64}",x) for x in (key,digest)):
        raise ValueError("invalid effect digest")
    with conn.cursor() as cur:
        cur.execute("SELECT public.upaoi_register_effect(%s,%s,%s,%s,%s,%s,%s)",
                    (tenant,run,worker,generation,seq,key,digest))
        if cur.fetchone()!=(seq,):
            raise RuntimeError("unexpected registration result")
    return seq
