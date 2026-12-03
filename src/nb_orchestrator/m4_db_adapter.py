"""DB-API compatible prototype for the M4 journal, no driver or connection ownership."""
from typing import Protocol
import json

class TransactionRejected(RuntimeError):
    pass

class JournalAdapter:
    def __init__(self,connection):
        self.connection=connection
    def append(self,*,tenant,run,expected,event,payload):
        if type(expected) is not int or not 1<=expected<2**63:
            raise ValueError("invalid expected sequence")
        if type(payload) is not dict:
            raise ValueError("payload must be object")
        data=json.dumps(payload,sort_keys=True,separators=(",",":"),allow_nan=False)
        if len(data.encode())>65536:
            raise ValueError("payload too large")
        if getattr(self.connection,"autocommit",True):
            raise TransactionRejected("transactional connection required")
        # Caller owns transaction and rollback; no implicit commits or retries.
        with self.connection.cursor() as cursor:
            cursor.execute("SELECT public.upaoi_append_event(%s,%s,%s,%s,%s::jsonb)",
                           (tenant,run,expected,event,data))
            row=cursor.fetchone()
            if row!=(expected,):
                raise TransactionRejected("unexpected journal result")
        return expected
