"""Thread-safe local cancellation; no forced interruption of external effects."""
from threading import Event, Lock
from dataclasses import dataclass

@dataclass(frozen=True)
class CancellationState:
    requested:bool
    reason:str|None

class Cancellation:
    _REASONS=frozenset({"operator","deadline","shutdown","budget"})
    def __init__(self):
        self._event=Event()
        self._lock=Lock()
        self._reason=None
    def request(self,reason):
        if reason not in self._REASONS:
            raise ValueError("unknown cancellation reason")
        with self._lock:
            if self._event.is_set():
                return False
            self._reason=reason
            self._event.set()
            return True
    def snapshot(self):
        with self._lock:
            return CancellationState(self._event.is_set(),self._reason)
    def may_start(self):
        return not self._event.is_set()
