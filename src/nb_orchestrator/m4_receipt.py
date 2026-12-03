"""Receipt metadata validation, not independent provider verification."""
import hashlib
import json
import re
_FIELDS={"provider","operation","request_id","payload_digest","observed_at"}
def receipt_digest(record):
    if type(record) is not dict or set(record)!=_FIELDS:
        raise ValueError("invalid receipt fields")
    for k in ("provider","operation","request_id"):
        if type(record[k]) is not str or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",record[k]):
            raise ValueError("invalid receipt identifier")
    if type(record["payload_digest"]) is not str or not re.fullmatch(r"[a-f0-9]{64}",record["payload_digest"]):
        raise ValueError("invalid payload digest")
    if type(record["observed_at"]) is not int or not 1<=record["observed_at"]<253402300800:
        raise ValueError("invalid receipt timestamp")
    raw=json.dumps(record,sort_keys=True,separators=(",",":")).encode()
    return hashlib.sha256(b"UPAOI/RECEIPT/V1\x00"+raw).hexdigest()
