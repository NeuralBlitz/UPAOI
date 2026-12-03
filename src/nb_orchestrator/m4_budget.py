"""Process-local resource budget for a future scheduler."""
from threading import Lock
from dataclasses import dataclass

@dataclass(frozen=True)
class BudgetSnapshot:
    limit:int
    reserved:int
    remaining:int

class WorkBudget:
    def __init__(self,limit:int):
        if type(limit) is not int or not 1<=limit<=10**9:
            raise ValueError("invalid budget")
        self._limit=limit
        self._reserved=0
        self._lock=Lock()
    def reserve(self,units:int)->bool:
        if type(units) is not int or not 1<=units<=self._limit:
            raise ValueError("invalid reservation")
        with self._lock:
            if units>self._limit-self._reserved:
                return False
            self._reserved+=units
            return True
    def snapshot(self):
        with self._lock:
            return BudgetSnapshot(self._limit,self._reserved,self._limit-self._reserved)
