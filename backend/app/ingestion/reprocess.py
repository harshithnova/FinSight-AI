"""Explicit reanalysis of a staged document. Upload deduplication stays unchanged."""
import argparse
import hashlib
import json
import shutil
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from ..core.config import ROOT, Settings
from ..db.connection import connect
from .intake import analyze, initialize
from .metadata import VERSION
from .understanding import understand


def reprocess(db, settings, uid, *, persist=False):
    uid = UUID(uid).hex
    row = db.execute("SELECT * FROM intake_documents WHERE id=?", (uid,)).fetchone()
    if row is None or row["storage_key"] != uid+".pdf":
        raise ValueError("Unknown staged document")
    folder = ROOT/settings.upload_dir
    source = folder/row["storage_key"]
    if source.is_symlink() or source.stat().st_size != row["size"]:
        raise ValueError("Archive integrity mismatch")
    with TemporaryDirectory(dir=folder) as work:
        path = Path(work)/"source.pdf"
        shutil.copyfile(source, path)
        with path.open("rb") as file:
            if hashlib.file_digest(file,"sha256").hexdigest() != row["sha256"]:
                raise ValueError("Archive integrity mismatch")
        payload = analyze(path, settings)
    original = db.execute("SELECT raw_text FROM intake_pages WHERE document_id=? ORDER BY pdf_page", (uid,))
    if payload["issue"] or payload["pages"] != [p[0] for p in original]:
        raise ValueError("Cannot reproduce the original text. Review the staged PDF.")
    result = understand(payload,settings,source,row["sha256"],json.loads(row["analysis"]))
    if persist:
        initialize(db)
        analysis = {k:v for k,v in result.items() if k!="status"}
        if row["version"] == VERSION:
            if result["understanding"].get("cache_hit"):
                prior = json.loads(row["analysis"])
                if any(value != prior.get(key) for key,value in analysis.items() if key!="understanding"):
                    raise ValueError("Changed detection requires a new detector version")
                return result
            if analysis != json.loads(row["analysis"]) or result["status"] != row["status"]:
                raise ValueError("Changed detection requires a new detector version")
            return result
        with db:
            cursor = db.execute("""UPDATE intake_documents SET analysis=?, version=?, status=?,
                updated_at=CURRENT_TIMESTAMP WHERE id=? AND sha256=? AND version=? AND analysis=?""",
                (json.dumps(analysis), VERSION, result["status"], uid, row["sha256"], row["version"], row["analysis"]))
            if cursor.rowcount != 1:
                raise ValueError("Concurrent modification. Run again.")
            db.execute("""INSERT OR IGNORE INTO intake_analysis_history(document_id,version,analysis,status)
                          VALUES(?,?,?,?)""", (uid,row["version"],row["analysis"],row["status"]))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("id",type=UUID)
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    settings = Settings()
    with connect(settings.database_path) as db:
        db.row_factory = sqlite3.Row
        result = reprocess(db, settings, args.id.hex, persist=args.save)
        print(args.id.hex, VERSION, result["status"], len(result["statements"]), result["warnings"])


if __name__ == "__main__":
    main()
