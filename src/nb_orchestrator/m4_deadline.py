"""Monotonic local deadline, not a distributed lease."""
import time
from dataclasses import dataclass
from typing import Callable

@dataclass(frozen=True)
class Deadline:
    expires_ns:int
    clock:Callable[[],int]
    @classmethod
    def start(cls,budget_ms:int,*,clock=time.monotonic_ns):
        if type(budget_ms) is not int or not 1<=budget_ms<=86_400_000:
            raise ValueError("invalid deadline budget")
        now=clock()
        if type(now) is not int or now<0:
            raise ValueError("invalid clock")
        return cls(now+budget_ms*1_000_000,clock)
    def remaining_ms(self):
        now=self.clock()
        if type(now) is not int or now<0:
            raise ValueError("invalid clock")
        return max(0,(self.expires_ns-now)//1_000_000)
    def allocate(self,*,cap_ms:int,reserve_ms:int=0):
        if type(cap_ms) is not int or type(reserve_ms) is not int or cap_ms<1 or reserve_ms<0:
            raise ValueError("invalid allocation")
        return max(0,min(cap_ms,self.remaining_ms()-reserve_ms))
