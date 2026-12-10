"""Read-only aggregate report of a trusted quota ledger."""
import sqlite3
from pathlib import Path
def inspect_quota(path):
    p=Path(path)
    if not p.is_absolute() or p.is_symlink() or not p.is_file():
        raise ValueError("invalid quota path")
    db=sqlite3.connect(p.as_uri()+"?mode=ro",uri=True,timeout=5)
    try:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        rows=db.execute("SELECT window_seconds,highest_bucket FROM admission_clock WHERE singleton=1").fetchall()
        if len(rows)!=1 or type(rows[0][0]) is not int or not 10<=rows[0][0]<=86400 or type(rows[0][1]) is not int or rows[0][1]<-1:
            raise ValueError("invalid quota clock metadata")
        duration,floor=rows[0]
        count,maximum=db.execute("SELECT count(*),max(window_bucket) FROM admission_quota").fetchone()
        bad=db.execute("SELECT count(*) FROM admission_quota WHERE typeof(used)!='integer' OR used<=0 OR window_bucket<0 OR window_bucket>?",(floor,)).fetchone()[0]
        return {"window_seconds":duration,"highest_bucket":floor,"rows":count,"latest_counter_bucket":maximum,"inconsistent_rows":bad,"consistent":bad==0}
    finally:
        db.close()
