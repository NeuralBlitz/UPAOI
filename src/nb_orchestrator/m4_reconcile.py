"""Recovery classification, never permission to dispatch."""
from enum import Enum
class Recovery(str,Enum):
    RESUME_READ="RESUME_READ"
    QUARANTINE="QUARANTINE"
    COMPLETE="COMPLETE"
    HOLD="HOLD"
def classify(*,risk,state,receipt_verified=False):
    if type(receipt_verified) is not bool or risk not in ("P0","P1","P2","P3"):
        raise ValueError("invalid recovery input")
    if state=="VERIFIED":
        return Recovery.COMPLETE if receipt_verified else Recovery.HOLD
    if state in ("IN_FLIGHT","UNKNOWN"):
        return Recovery.QUARANTINE
    if state=="PENDING" and risk=="P0":
        return Recovery.RESUME_READ
    return Recovery.HOLD
