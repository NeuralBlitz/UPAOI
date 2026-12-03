"""Pure M4 retry decision; no sleep, adapter dispatch, or write authorization."""
from dataclasses import dataclass

@dataclass(frozen=True)
class RetryDecision:
    retry: bool
    delay_ms: int
    reason: str

def decide_retry(*, risk: str, outcome: str, attempts: int, remaining_ms: int,
                 max_attempts: int = 3, base_delay_ms: int = 250,
                 max_delay_ms: int = 5000) -> RetryDecision:
    """Retry only explicitly classified transient P0 failures.

    The caller owns monotonic elapsed time, jitter, per-attempt timeout and
    authority validation. Unknown external effects are never retried.
    """
    values = (attempts, remaining_ms, max_attempts, base_delay_ms, max_delay_ms)
    if (any(type(v) is not int for v in values)
            or not 1 <= attempts <= 100 or not 0 <= remaining_ms <= 86400000
            or not 1 <= max_attempts <= 10
            or not 1 <= base_delay_ms <= max_delay_ms <= 60000):
        raise ValueError("invalid retry budget")
    if risk != "P0" or outcome != "TRANSIENT_READ_FAILURE":
        return RetryDecision(False, 0, "not safely retryable")
    if attempts >= max_attempts:
        return RetryDecision(False, 0, "attempt budget exhausted")
    delay = min(max_delay_ms, base_delay_ms * 2**(attempts-1))
    if delay >= remaining_ms:
        return RetryDecision(False, 0, "deadline budget exhausted")
    return RetryDecision(True, delay, "bounded transient read retry")
