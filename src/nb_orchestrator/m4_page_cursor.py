"""HMAC-protected offline cursor; authorization must still run independently."""
import base64
import hashlib
import hmac
import json
import re

def issue(key,tenant,run,seq):
    if type(key) is not bytes or len(key)<32 or type(seq) is not int or not 0<=seq<2**63:
        raise ValueError("invalid cursor parameters")
    if any(type(v) is not str or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,200}",v) for v in (tenant,run)):
        raise ValueError("invalid stream")
    data=json.dumps([tenant,run,seq],separators=(",",":")).encode()
    tag=hmac.digest(key,b"UPAOI/CURSOR/V1\x00"+data,"sha256")
    return base64.urlsafe_b64encode(data+tag).decode()
def verify(key,token,tenant,run):
    try:
        if type(token) is not str or len(token)>1024:
            raise ValueError()
        raw=base64.b64decode(token,altchars=b"-_",validate=True)
        data,tag=raw[:-32],raw[-32:]
        t,r,s=json.loads(data)
        if t!=tenant or r!=run or not hmac.compare_digest(issue(key,t,r,s),token):
            raise ValueError()
        return s
    except (ValueError,TypeError,UnicodeError,OverflowError):
        raise ValueError("invalid cursor") from None
