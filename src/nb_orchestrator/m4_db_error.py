"""Classify SQLSTATE for operator decisions, not automatic effect retries."""
from enum import Enum
class Failure(str,Enum):
    CONTENTION="CONTENTION"
    INVALID_REQUEST="INVALID_REQUEST"
    DENIED="DENIED"
    UNKNOWN_COMMIT="UNKNOWN_COMMIT"
    HOLD="HOLD"
def classify_sqlstate(sqlstate,*,commit_attempted=False):
    if type(commit_attempted) is not bool:
        raise ValueError("invalid commit flag")
    if commit_attempted and (sqlstate is None or (isinstance(sqlstate,str) and sqlstate.startswith("08"))):
        return Failure.UNKNOWN_COMMIT
    if sqlstate in ("40001","40P01","55P03"):
        return Failure.CONTENTION
    if sqlstate in ("42501","28000","28P01"):
        return Failure.DENIED
    if sqlstate in ("22023","23503","23505","23514"):
        return Failure.INVALID_REQUEST
    return Failure.HOLD
