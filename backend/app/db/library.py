from pathlib import Path


def initialize(db):
    db.executescript(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8-sig"))


def rebuild(db):
    with db:
        db.execute("DELETE FROM chunks_fts")
        db.execute("INSERT INTO chunks_fts(rowid,body) SELECT id,body FROM chunks")


def counts(db):
    return {table: db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            for table in ("companies", "reports", "pages", "chunks", "chunks_fts")}
