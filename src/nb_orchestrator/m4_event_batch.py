"""Validate read-back page ordering and stream identity."""
from dataclasses import dataclass
@dataclass(frozen=True)
class Batch:
    last_seq:int
    count:int
def validate_batch(rows,*,tenant,run,after,limit=100):
    if type(after) is not int or after<0 or type(limit) is not int or not 1<=limit<=1000:
        raise ValueError("invalid page bounds")
    if type(rows) is not list or len(rows)>limit:
        raise ValueError("invalid page size")
    seq=after
    for row in rows:
        if type(row) is not dict or row.get("tenant_id")!=tenant or row.get("run_id")!=run:
            raise ValueError("stream mismatch")
        if type(row.get("seq")) is not int or row["seq"]!=seq+1:
            raise ValueError("event sequence mismatch")
        if type(row.get("payload")) is not dict:
            raise ValueError("invalid event payload")
        seq+=1
    return Batch(seq,len(rows))
