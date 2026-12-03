"""Stable logical effect identities; no authority or dispatch."""
import hashlib
import json
import re

def _encode(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")

def effect_identity(*, tenant, run, step, operation, arguments):
    fields=(tenant,run,step,operation)
    if any(type(v) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,199}",v) for v in fields):
        raise ValueError("invalid effect identity")
    if type(arguments) is not dict:
        raise ValueError("arguments must be a JSON object")
    raw=_encode(arguments)
    if len(raw)>65536:
        raise ValueError("effect payload too large")
    return {
        "effect_key":hashlib.sha256(b"UPAOI/EFFECT/V1\x00"+_encode(fields)).hexdigest(),
        "payload_digest":hashlib.sha256(b"UPAOI/PAYLOAD/V1\x00"+raw).hexdigest(),
    }
