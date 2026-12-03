"""Read-only aggregate semantic diagnostic of a trusted execution store."""
import sqlite3
from pathlib import Path
def check_checkpoint_events(path):
    p=Path(path)
    if not p.is_absolute() or p.is_symlink() or not p.is_file():
        raise ValueError("invalid store path")
    db=sqlite3.connect(p.as_uri()+"?mode=ro",uri=True,timeout=5)
    try:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        missing=db.execute("""SELECT count(*) FROM step_results s WHERE NOT EXISTS
            (SELECT 1 FROM events e WHERE e.request_id=s.request_id AND e.step_id=s.step_id AND e.event_type='STEP_COMPLETED')""").fetchone()[0]
        orphan=db.execute("""SELECT count(*) FROM events e WHERE e.event_type='STEP_COMPLETED' AND NOT EXISTS
            (SELECT 1 FROM step_results s WHERE s.request_id=e.request_id AND s.step_id=e.step_id)""").fetchone()[0]
        duplicate=db.execute("""SELECT count(*) FROM (SELECT request_id,step_id FROM events WHERE event_type='STEP_COMPLETED'
            GROUP BY request_id,step_id HAVING count(*)>1)""").fetchone()[0]
        return {"missing_completion":missing,"orphan_completion":orphan,"duplicate_completion":duplicate,
                "consistent":not (missing or orphan or duplicate)}
    finally:
        db.close()
