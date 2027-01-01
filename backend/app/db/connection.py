import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from ..core.config import ROOT


@contextmanager
def connect(path: Path):
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(target, timeout=2, check_same_thread=False)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        yield db


def probe(path: Path) -> bool:
    with connect(path) as db:
        db.execute("SELECT count(*) FROM main.sqlite_schema").fetchone()
        try:
            db.execute("CREATE VIRTUAL TABLE temp.probe USING fts5(body)")
        except sqlite3.OperationalError as exc:
            if "no such module: fts5" in str(exc):
                return False
            raise
        db.execute("INSERT INTO probe VALUES ('ready')")
        return db.execute("SELECT 1 FROM probe WHERE probe MATCH 'ready'").fetchone() == (1,)
