"""Internal database adapter; never calls an external provider."""
def transition(conn,*,tenant,run,worker,generation,seq,key,prior,next_state,receipt=None):
    if getattr(conn,"autocommit",True):
        raise ValueError("transaction required")
    if any(type(x) is not int or not 1<=x<2**63 for x in (generation,seq)):
        raise ValueError("invalid generation or sequence")
    with conn.cursor() as cur:
        cur.execute("SELECT public.upaoi_fenced_effect_transition(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (tenant,run,worker,generation,seq,key,prior,next_state,receipt))
        if cur.fetchone()!=(seq,):
            raise RuntimeError("unexpected transition result")
    return seq
