"""Process-local metric collector with a fixed label vocabulary."""
from threading import Lock
from collections import Counter
_OPERATIONS=frozenset({"admission","journal","lease","effect","provider"})
_OUTCOMES=frozenset({"ok","denied","failed","timeout","unknown"})
class Metrics:
    def __init__(self):
        self._lock=Lock()
        self._counts=Counter()
    def record(self,operation,outcome):
        if operation not in _OPERATIONS or outcome not in _OUTCOMES:
            raise ValueError("unsupported metric label")
        with self._lock:
            self._counts[operation,outcome]+=1
    def snapshot(self):
        with self._lock:
            return [{"operation":op,"outcome":out,"count":count} for (op,out),count in sorted(self._counts.items())]
