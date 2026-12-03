"""Offline diagnostic for a quiesced execution database, not a restore proof."""
from pathlib import Path
import sqlite3

class StoreInspectionFailed(RuntimeError):
    pass

def inspect_execution_store(path: str | Path) -> dict:
    """Return structural checks and aggregate counts; never expose stored output."""
    try:
        target = Path(path)
        if not target.is_absolute() or target.is_symlink() or not target.is_file():
            raise ValueError("invalid store path")
        conn = sqlite3.connect(target.as_uri()+"?mode=ro", uri=True, timeout=5)
        try:
            conn.execute("PRAGMA query_only=ON")
            conn.execute("BEGIN")
            if conn.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise ValueError("integrity failure")
            if conn.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise ValueError("foreign key failure")
            counts = {}
            for table in ("executions", "step_results", "events"):
                counts[table] = conn.execute("SELECT count(*) FROM "+table).fetchone()[0]
            claims = conn.execute("SELECT count(*) FROM executions WHERE claim_token IS NOT NULL").fetchone()[0]
            return {"schema":"upaoi.store-inspection.v1", "structural_checks_passed":True,
                    "counts":counts, "claimed_runs":claims, "restore_verified":False,
                    "release_approved":False}
        finally:
            conn.close()
    except (OSError, sqlite3.Error, ValueError, TypeError):
        raise StoreInspectionFailed("execution store inspection failed") from None
