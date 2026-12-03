"""Bounded dependency readiness; no probes or network calls performed here."""
from dataclasses import dataclass
_REQUIRED=frozenset({"identity","journal","lease","effects","audit"})
@dataclass(frozen=True)
class Readiness:
    ready:bool
    unavailable:tuple[str,...]
def aggregate(probes):
    if type(probes) is not dict or set(probes)!=_REQUIRED:
        raise ValueError("incomplete dependency readiness evidence")
    if any(type(value) is not bool for value in probes.values()):
        raise ValueError("invalid probe status")
    missing=tuple(sorted(k for k,v in probes.items() if not v))
    return Readiness(not missing,missing)
