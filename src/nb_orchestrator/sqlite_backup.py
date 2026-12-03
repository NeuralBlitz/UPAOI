"""Operator-only backup of a trusted SQLite file, never invoked by HTTP."""
import os
import sqlite3
from pathlib import Path

def backup_database(source, destination):
    src,dst=Path(source),Path(destination)
    if not src.is_absolute() or not dst.is_absolute() or not src.is_file() or src.is_symlink():
        raise ValueError("absolute trusted source and new destination required")
    fd=os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    os.close(fd)
    try:
        origin=sqlite3.connect(src.as_uri()+"?mode=ro",uri=True,timeout=5)
        try:
            out=sqlite3.connect(dst,timeout=5)
            try:
                origin.backup(out)
                if out.execute("PRAGMA quick_check").fetchall()!=[("ok",)]:
                    raise RuntimeError("backup integrity check failed")
            finally:
                out.close()
        finally:
            origin.close()
    except BaseException:
        dst.unlink(missing_ok=True)
        raise
    return {"backup_created":True,"quick_check_passed":True,"restore_verified":False}
