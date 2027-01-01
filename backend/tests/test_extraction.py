from decimal import Decimal
import sqlite3

from fastapi.testclient import TestClient
import pymupdf
import pytest

from backend.app.core.config import Settings
from backend.app.db.connection import connect
from backend.app.db.library import initialize, counts
from backend.app.extraction.cli import review
from backend.app.extraction.layout import amount, Cell, extract
from backend.app.extraction.pipeline import migrate, run
from backend.app.ingestion.importer import ingest
from backend.app.main import create_app
from eval.evaluate_extraction import check, evaluate, EXPECTED


@pytest.mark.parametrize("raw,expected", [
    ("1,23,456", "123456"), ("123,456", "123456"), ("1,234,567", "1234567"),
    ("(1,250)", "-1250"), ("-25", "-25"), ("0", "0"), ("₹ 1,23,456.750", "123456.750"),
    ("INR 1\u00a0234", "1234"), (" 42, 551 ", "42551"), ("−₹ 14.25", "-14.25"),
    ("", None), ("—", None), ("-", None), ("  ", None)])
def test_amount(raw, expected):
    assert amount(raw) == (Decimal(expected) if expected else None)


@pytest.mark.parametrize("raw", ["12,34", "2,333,44", "123,45,678", "(−1)", "USD 14", "NaN",
                                 "3e4", "1.2.3", "1,,200", "1,2,300", "1 2"])
def test_malformed(raw):
    with pytest.raises(ValueError):
        amount(raw)


def table():
    return [[Cell(label, (x, 0, x+20, 10)) for x, label in row] for row in [
        [(10, "Consolidated Statement of Profit and Loss")], [(200, "INR crore")],
        [(200, "Year ended March 31,")], [(200, "2025"), (300, "2024")],
        [(10, "Revenue from operations"), (140, "9"), (200, "500"), (300, "400")],
        [(10, "Tax expense")], [(10, "Profit for the year"), (200, "65"), (300, "50")],
        [(10, "Other comprehensive income")],
        [(10, "Profit for the year"), (200, "15"), (300, "20")]]]


def test_reversed_multiline_note():
    rows = table()
    rows[3] = [Cell("2024", (200, 0, 220, 10)), Cell("2025", (300, 0, 320, 10))]
    rows[4][0] = Cell("operations", (10, 0, 90, 10))
    rows.insert(4, [Cell("Revenue from", (10, 0, 100, 10))])
    cells, _ = extract(rows, 2025)
    assert len(cells) == 4
    assert [(c["period_end"], c["parsed_value"]) for c in cells[:2]] == [
        ("2024-03-31", "500"), ("2025-03-31", "400")]


@pytest.mark.parametrize("index,label", [(0, "Standalone Statement of Profit and Loss"),
    (0, "Table of Contents"), (1, "USD crore"), (1, "INR million"),
    (2, "Year ended December 31"), (3, "2022"), (3, "")])
def test_bad_context(index, label):
    rows = table()
    rows[index][0] = Cell(label, rows[index][0].box)
    assert not extract(rows, 2025)[0]


@pytest.mark.parametrize("index,label", [(4, "Total income"), (4, "Other income"),
    (4, "Segment revenue"), (6, "Profit before tax"), (6, "Operating profit"),
    (6, "Total comprehensive income"), (6, "Profit attributable to shareholders"),
    (6, "Non-controlling interests"), (6, "")])
def test_exclusions(index, label):
    rows = table()
    rows[index][0] = Cell(label, rows[index][0].box)
    cells, _ = extract(rows, 2025)
    assert len(cells) == 2 and all(c["raw_label"] != label for c in cells)


@pytest.fixture
def env(tmp_path):
    settings = Settings(_env_file=None, database_path=tmp_path / "test.db", raw_dir=tmp_path / "raw")
    with connect(settings.database_path) as db:
        initialize(db)
        yield db, settings, tmp_path / "synthetic.pdf"


def seed(env, mode="normal"):
    db, cfg, path = env
    with pymupdf.open() as doc:
        for _ in range(2 if mode == "pages" else 1):
            page = doc.new_page()
            rows = table()
            if mode == "duplicate":
                rows.insert(5, rows[4])
            if mode == "ambiguous":
                rows[4].append(Cell("42", (232, 0, 252, 10)))
            if mode == "missing":
                rows.pop(6)
            for i, row in enumerate(rows):
                for c in row:
                    page.insert_text((c.box[0], 50 + i*20), c.raw, fontsize=9)
        doc.save(path)
    ingest(db, cfg, "INFY", path)
    before = counts(db)
    migrate(db)
    migrate(db)
    result = run(db, cfg, "INFY")
    assert counts(db) == before
    return result


@pytest.mark.parametrize("mode", ["duplicate", "ambiguous", "pages"])
def test_ambiguity(env, mode):
    seed(env, mode)
    db, cfg, _ = env
    assert db.execute("SELECT extraction_status FROM candidates WHERE id=1").fetchone()[0] == "needs_review"
    with pytest.raises(sqlite3.IntegrityError):
        review(db, cfg, 1, "approve")
    assert not db.execute("SELECT * FROM reviews").fetchall()


def test_missing(env):
    assert len(seed(env, "missing")[1]["missing"]) == 2


def test_review_api(env):
    db, cfg, _ = env
    client = TestClient(create_app(cfg))
    url = "/api/v1/facts"
    assert client.get(url).json() == []
    seed(env)
    assert client.get(url).json() == []
    review(db, cfg, 1, "approve")
    review(db, cfg, 2, "reject")
    with pytest.raises(ValueError):
        review(db, cfg, 3, "correct", "7")
    review(db, cfg, 3, "correct", "7.25", "synthetic review")
    assert run(db, cfg, "INFY")[0] == "unchanged"
    assert db.execute("SELECT count(*) FROM candidates").fetchone()[0] == 4
    a, b = client.get(url + "?company=INFY&fiscal_year=2025").json()
    assert a["amount_crore"] == "7.25" and a["raw_value"] == "65"
    assert a["correction_note"] == "synthetic review" and a["bbox"] and a["pdf_page"] == 1
    assert b["amount_crore"] == "500" and b["year_header"]
    for query in ["?company=TCS", "?fiscal_year=2024"]:
        assert client.get(url + query).json() == []
    for query in ["?company=X", "?fiscal_year=abc", "?fiscal_year=1"]:
        assert client.get(url + query).status_code == 422
    with pytest.raises(sqlite3.IntegrityError):
        review(db, cfg, 1, "approve")
    with pytest.raises(sqlite3.IntegrityError), db:
        db.execute("UPDATE candidates SET parsed_value='88'")
    with pytest.raises(sqlite3.IntegrityError), db:
        db.execute("INSERT INTO facts VALUES(NULL,4,1,'profit_for_year','2024-03-31','50')")
    with pytest.raises(sqlite3.IntegrityError), db:
        db.execute("INSERT INTO facts VALUES(NULL,1,2,'revenue_from_operations','2025-03-31','500')")
    db.execute("UPDATE reports SET active=0")
    db.commit()
    assert client.get(url).json() == []
    with pytest.raises(ValueError):
        review(db, cfg, 4, "approve")
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_rollback(env):
    db, cfg, _ = env
    seed(env)
    db.execute("CREATE TRIGGER stop BEFORE INSERT ON reviews BEGIN SELECT raise(ABORT,'stop'); END")
    with pytest.raises(sqlite3.IntegrityError):
        review(db, cfg, 1, "approve")
    assert not db.execute("SELECT * FROM facts").fetchall()


def test_evaluation():
    refs = [dict(company=c, metric=m, period_end=y, expected="12", currency="INR",
                 unit="crore", scope="consolidated", sha256="synthetic", pdf_page="2",
                 printed_page="4", source_url="fixture", verification="human_approved")
            for c, m, y in sorted(EXPECTED)]
    ref = refs[0]
    row = dict(ref, parsed_value="12", extraction_status="extracted", extraction_version="test",
               fact_id=None, amount_crore=None)
    assert check(ref, [row])[0]
    assert not check(ref, [row, row])[0]
    for k in ("company", "metric", "period_end", "parsed_value", "scope", "currency", "unit",
              "pdf_page", "sha256", "source_url", "printed_page", "extraction_status"):
        assert not check(ref, [dict(row, **{k: "999"})])[0]
    scored = evaluate(refs, [row], "test")
    assert len(scored) == 8 and sum(s["raw"] for s in scored) == 1
    assert all(s["reviewed"] is None for s in scored)
    corrected = dict(row, parsed_value="13", amount_crore="12", fact_id=1)
    result = evaluate(refs, [corrected], "test")[0]
    assert result["reviewed"] and not result["raw"]
    refs[0]["verification"] = "pending"
    assert evaluate(refs, [row], "test")[0]["raw"] is None
