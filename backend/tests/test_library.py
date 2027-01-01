import sqlite3
from pathlib import Path

import httpx2
import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.db.connection import connect
from backend.app.db.library import counts, initialize, rebuild
from backend.app.ingestion import importer, sources
from backend.app.ingestion.chunking import chunks
from backend.app.main import create_app


@pytest.fixture
def env(tmp_path):
    settings = Settings(_env_file=None, raw_dir=tmp_path / "raw",
                        database_path=tmp_path / "library.db", chunk_size=1200, chunk_overlap=150)
    with connect(settings.database_path) as db:
        initialize(db)
        initialize(db)
        yield db, settings


def fixture(path: Path, marker="alpha"):
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "Synthetic test only: risk management " + marker)
        pdf.new_page()
        pdf.new_page().insert_text((72, 72), "Synthetic test only: risk assessment omega")
        pdf.save(path)
    return path


def test_import(env, tmp_path):
    db, cfg = env
    file = fixture(tmp_path / "test.pdf")
    assert importer.ingest(db, cfg, "INFY", file) == dict(
        id=1, status="active", pages=3, chunks=2, sparse_pages=1)
    before = counts(db)
    assert importer.ingest(db, cfg, "INFY", file.rename(tmp_path / "renamed.pdf"))["status"] == "duplicate"
    assert counts(db) == before
    assert db.execute("SELECT pdf_page,printed_page FROM pages ORDER BY id").fetchall() == [
        (1, None), (2, None), (3, None)]
    assert db.execute("SELECT raw_text FROM pages WHERE pdf_page=2").fetchone()[0] == ""
    assert not db.execute("PRAGMA foreign_key_check").fetchall()
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO pages(report_id,pdf_page,raw_text) VALUES(1,1,'x')")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO pages(report_id,pdf_page,raw_text) VALUES(42,1,'x')")


def test_review(env, tmp_path):
    db, cfg = env
    for marker in ["first", "second"]:
        status = importer.ingest(db, cfg, "TCS", fixture(tmp_path / marker, marker))["status"]
    assert status == "pending review"
    assert len(list(cfg.storage.glob("*.pdf"))) == 2
    client = TestClient(create_app(cfg))
    assert client.get("/api/v1/search?q=second").json() == []
    importer.activate(db, db.execute("SELECT sha256 FROM reports WHERE id=2").fetchone()[0])
    assert client.get("/api/v1/search?q=second").json()[0]["report_id"] == 2
    assert client.get("/api/v1/search?q=first").json() == []


@pytest.mark.parametrize("payload", [b"<html>", b"%PDF-partial", b"%PDF-broken%%EOF", None])
def test_bad_file(env, tmp_path, payload):
    db, cfg = env
    path = tmp_path / "bad.pdf"
    if payload:
        path.write_bytes(payload)
    with pytest.raises((ValueError, OSError, pymupdf.FileDataError)):
        importer.ingest(db, cfg, "TCS", path)
    assert not any(counts(db).values())
    assert not list(cfg.storage.iterdir())


@pytest.mark.parametrize("status", [200, 302, 403, 429])
def test_download(env, tmp_path, monkeypatch, status):
    db, cfg = env
    data = fixture(tmp_path / "sample.pdf").read_bytes()
    calls = []

    def respond(request):
        calls.append(str(request.url))
        return httpx2.Response(status, content=data, headers={
            "location": "https://example.org", "retry-after": "90"})

    client = httpx2.Client(transport=httpx2.MockTransport(respond))
    monkeypatch.setattr(sources.http, "Client", lambda **kw: client)
    if status == 200:
        assert importer.ingest(db, cfg, "TCS")["pages"] == 3
    else:
        with pytest.raises(ValueError):
            importer.ingest(db, cfg, "TCS")
    assert calls == [sources.SOURCES["TCS"][1]]


def test_rollback(env, tmp_path):
    db, cfg = env
    db.execute("""CREATE TRIGGER fail BEFORE INSERT ON pages WHEN new.pdf_page=2
                  BEGIN SELECT raise(ABORT, 'stop'); END""")
    with pytest.raises(sqlite3.IntegrityError):
        importer.ingest(db, cfg, "TCS", fixture(tmp_path / "test.pdf"))
    assert not any(counts(db).values())
    assert not list(cfg.storage.iterdir())


def test_chunking():
    assert list(chunks("  ")) == []
    assert list(chunks("Heading\n\n₹ 1,23,456.78%")) == ["Heading\n\n₹ 1,23,456.78%"]
    text = "x" * 400 + "\n\n" + "paragraph " * 100
    parts = list(chunks(text, 100, 15))
    assert parts == list(chunks(text, 100, 15))
    assert all(0 < len(piece) <= 100 for piece in parts)
    assert list(chunks("a" * 100 + "b" * 5, 100, 15))[1] == "a" * 15 + "b" * 5
    with pytest.raises(ValueError):
        list(chunks("a", 10, 10))


def test_sync(env, tmp_path):
    db, cfg = env
    importer.ingest(db, cfg, "INFY", fixture(tmp_path / "a.pdf"))
    db.execute("UPDATE chunks SET body='edited' WHERE id=1")
    assert db.execute("SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH 'edited'").fetchall() == [(1,)]
    db.execute("DELETE FROM chunks WHERE id=1")
    assert counts(db)["chunks_fts"] == 1
    db.execute("DELETE FROM chunks_fts")
    rebuild(db)
    assert db.execute("SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH 'omega'").fetchone() == (2,)


def test_api(env, tmp_path):
    db, cfg = env
    client = TestClient(create_app(cfg), base_url="http://testserver/api/v1/")
    assert client.get("reports").json() == []
    for code in sources.SOURCES:
        importer.ingest(db, cfg, code, fixture(tmp_path / code, code))
    assert len(client.get("companies").json()) == 2
    assert client.get("reports?company=TCS").json()[0]["id"] == 2
    assert client.get("reports/1/pdf").content == (tmp_path / "INFY").read_bytes()
    assert client.get("reports/99/pdf").status_code == 404
    for q in ["!!!", '"*()', "unmatched", "omega management"]:
        assert client.get("search", params={"q": q}).json() == []
    for bad in ["", "?q=%20", "?q=x&limit=11", "?q=x&company=BAD", "?q=x&report_year=x"]:
        assert client.get("search" + bad).status_code == 422
    assert client.get("search?q=risk&report_year=2024").json() == []
    assert len(client.get("search?q=risk&limit=1").json()) == 1
    hit, = client.get("search", params={"q": '"risk management"', "company": "TCS"}).json()
    assert hit["pdf_page"] == 1 and hit["source_url"] == sources.SOURCES["TCS"][1]
    assert hit["report_year"] == 2025 and hit["report_id"] == 2
    (cfg.storage / db.execute("SELECT local_key FROM reports WHERE id=1").fetchone()[0]).unlink()
    assert client.get("reports/1/pdf").status_code == 404
    db.execute("UPDATE reports SET local_key='../TCS' WHERE id=2")
    db.commit()
    assert client.get("reports/2/pdf").status_code == 404


@pytest.mark.parametrize("body", [b"<html>error</html>", b"%PDF-too big"])
def test_reject_http_body(env, monkeypatch, body):
    db, cfg = env
    cfg.max_pdf_bytes = 10 if body.startswith(b"%PDF") else 1000
    client = httpx2.Client(transport=httpx2.MockTransport(lambda r: httpx2.Response(200, content=body)))
    monkeypatch.setattr(sources.http, "Client", lambda **kw: client)
    with pytest.raises(ValueError):
        importer.ingest(db, cfg, "INFY")
    assert not list(cfg.storage.iterdir())


def test_retry(env, tmp_path, monkeypatch):
    db, cfg = env
    data = fixture(tmp_path / "example.pdf").read_bytes()
    replies = iter([httpx2.Response(503), httpx2.Response(200, content=data)])
    client = httpx2.Client(transport=httpx2.MockTransport(lambda r: next(replies)))
    monkeypatch.setattr(sources.http, "Client", lambda **kw: client)
    monkeypatch.setattr(sources.time, "sleep", lambda seconds: None)
    assert importer.ingest(db, cfg, "INFY")["status"] == "active"


def test_heading_priority_and_stable_order(env, tmp_path):
    from backend.app.db.search import search

    db, cfg = env
    importer.ingest(db, cfg, "INFY", fixture(tmp_path / "sample.pdf"))
    db.execute("UPDATE chunks SET body='risk management risk management' WHERE id=1")
    db.execute("UPDATE chunks SET body=? WHERE id=2", ("Risk management\n" + "detail " * 50,))
    assert search(db, "risk management", limit=1)[0]["pdf_page"] == 3
    db.execute("UPDATE chunks SET body='risk management'")
    assert [hit["chunk_id"] for hit in search(db, "risk management")] == [1, 2]
