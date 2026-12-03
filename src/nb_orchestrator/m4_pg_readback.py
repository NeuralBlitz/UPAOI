"""Trusted read-back of a bounded, contiguous journal page."""
def read_events(conn,*,tenant,run,after=0,limit=100):
    if type(after) is not int or after<0 or type(limit) is not int or not 1<=limit<=1000:
        raise ValueError("invalid page bounds")
    with conn.cursor() as cur:
        cur.execute("SELECT seq,event_type,payload FROM public.upaoi_execution_event WHERE tenant_id=%s AND run_id=%s AND seq>%s ORDER BY seq LIMIT %s",(tenant,run,after,limit))
        rows=cur.fetchall()
    if len(rows)>limit or any(type(row[0]) is not int or row[0]!=after+i or type(row[2]) is not dict for i,row in enumerate(rows,1)):
        raise ValueError("journal page inconsistent")
    return [{"seq":seq,"event_type":kind,"payload":payload} for seq,kind,payload in rows]
