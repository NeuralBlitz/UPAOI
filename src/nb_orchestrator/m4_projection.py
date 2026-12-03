"""Pure M4 reference projection, not connected to the current SQLite engine."""
from dataclasses import dataclass
from typing import Iterable

class ProjectionRejected(ValueError):
    pass

@dataclass(frozen=True)
class JournalRecord:
    tenant_id: str
    run_id: str
    seq: int
    event_type: str

_TRANSITIONS = {
    None: {"RECEIVED"},
    "RECEIVED": {"RUNNING", "BLOCKED", "FAILED"},
    "RUNNING": {"COMPLETED", "BLOCKED", "FAILED"},
    "FAILED": {"RUNNING"},
    "BLOCKED": set(),
    "COMPLETED": set(),
}

@dataclass(frozen=True)
class RunProjection:
    tenant_id: str
    run_id: str
    last_seq: int
    status: str

def replay(records: Iterable[JournalRecord], *, tenant_id: str, run_id: str) -> RunProjection:
    """Reject gaps, foreign streams, and unsupported lifecycle transitions.

    FAILED -> RUNNING is a lifecycle projection only, not permission to replay
    external effects. Step/effect events are intentionally outside this model.
    """
    status = None
    seq = 0
    if not tenant_id or not run_id:
        raise ProjectionRejected("stream identity required")
    for record in records:
        if (not isinstance(record, JournalRecord)
                or (record.tenant_id, record.run_id) != (tenant_id, run_id)
                or type(record.seq) is not int or record.seq != seq + 1
                or not isinstance(record.event_type, str)
                or record.event_type not in _TRANSITIONS[status]):
            raise ProjectionRejected("invalid ordered lifecycle event")
        status = record.event_type
        seq = record.seq
    if status is None:
        raise ProjectionRejected("empty stream")
    return RunProjection(tenant_id, run_id, seq, status)
