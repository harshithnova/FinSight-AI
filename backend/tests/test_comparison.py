from decimal import Decimal as D

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.db.connection import connect
from backend.app.db.library import initialize
from backend.app.extraction.pipeline import migrate
from backend.app.ingestion.sources import SOURCES
from backend.app.main import create_app
from backend.app.services.comparison import calculate_row, ranking
from backend.app.services.financial_calculations import (
    Unavailable, change, display, growth, margin, margin_change,
)
from backend.app.services.financial_validation import PROFIT, REVENUE, validate


@pytest.mark.parametrize("a,b,d,g", [
    ("120", "100", "20", "20"), ("75", "100", "-25", "-25"),
    ("42", "42", "0", "0"), ("0", "10", "-10", "-100"),
    ("0.33", "0.30", "0.03", "10"), ("-5", "10", "-15", "-150"),
])
def test_change_growth(a, b, d, g):
    for revenue in ([True, False] if D(a) >= 0 else [False]):
        assert change(D(a), D(b), revenue=revenue) == D(d)
        assert growth(D(a), D(b), revenue=revenue) == D(g)


@pytest.mark.parametrize("fn,args,reason", [
    (change, (None, D(1)), "missing_current_value"),
    (change, (D(1), None), "missing_previous_value"),
    (growth, (None, D(1)), "missing_current_value"),
    (growth, (D(1), None), "missing_previous_value"),
    (growth, (D(2), D(0)), "zero_denominator"),
    (growth, (D(2), D(-1)), "negative_profit_baseline"),
    (margin, (None, D(4)), "missing_current_value"),
    (margin, (D(1), None), "missing_current_value"),
    (margin, (D(1), D(0)), "zero_denominator"),
    (margin, (D(1), D(-4)), "negative_revenue"),
    (margin_change, (D(4), D(10), None, D(2)), "missing_previous_value"),
    (margin_change, (D(4), D(10), D(1), D(0)), "zero_denominator"),
    (margin, (1.2, D(2)), "invalid_number"),
])
def test_unavailable(fn, args, reason):
    with pytest.raises(Unavailable, match=reason):
        fn(*args)


def test_revenue_and_losses():
    for a, b in [(-1, 2), (2, -1)]:
        with pytest.raises(Unavailable, match="negative_revenue"):
            growth(D(a), D(b), revenue=True)
    with pytest.raises(Unavailable, match="zero_denominator"):
        growth(D(1), D(0), revenue=True)
    assert change(D(2), D(-1)) == 3
    assert margin(D(-5), D(20)) == -25
    assert margin(D(0), D(20)) == 0
    assert margin(D(5), D(20)) == 25


def test_margin_precision():
    assert display(D("1.005")) == "1.01"
    assert display(D("-1.005")) == "-1.01"
    assert display(margin_change(D(1), D(3), D(1), D(6))) == "16.67"
    assert display(margin_change(D(1), D(6), D(1), D(3))) == "-16.67"
    assert margin_change(D(2), D(6), D(1), D(3)) == 0
    assert str(growth(D(4), D(3))).startswith("33." + "3"*40)


def sample(**fields):
    return dict(dict(fact_id=1, candidate_id=1, company="INFY", metric=REVENUE,
                     period_end="2025-03-31", fiscal_year=2025, amount_crore="123.45",
                     decision="approve", reviewed_at="synthetic", active=1, unit="crore",
                     scope="consolidated", currency="INR", report_id=1, report_year=2025,
                     sha256="a"*64, source_url=SOURCES["INFY"][1], pdf_page=4,
                     bbox=[1, 2, 3, 4], raw_label="Revenue from operations", raw_value="123.45",
                     year_header="March 31, 2025", validation_reason="ok"), **fields)


@pytest.mark.parametrize("changes,reason", [
    ({"company": "TCS"}, "company_mismatch"), ({"currency": "USD"}, "incompatible_currency"),
    ({"unit": "million"}, "incompatible_unit"), ({"scope": "standalone"}, "incompatible_scope"),
    ({"metric": PROFIT}, "metric_mismatch"), ({"raw_label": "Other income"}, "metric_mismatch"),
    ({"period_end": "2025-12-31"}, "period_mismatch"), ({"fiscal_year": 2023}, "period_mismatch"),
    ({"year_header": "2024"}, "period_mismatch"), ({"active": 0}, "inactive_report"),
    ({"source_url": None}, "missing_evidence"), ({"bbox": []}, "missing_evidence"),
    ({"decision": "reject"}, "unapproved_fact"), ({"fact_id": None}, "unapproved_fact"),
    ({"amount_crore": "NaN"}, "invalid_number"), ({"amount_crore": 1.0}, "invalid_number"),
    ({"amount_crore": "-1"}, "negative_revenue"), ({"sha256": "bad"}, "invalid_report"),
])
def test_validation(changes, reason):
    with pytest.raises(Unavailable, match=reason):
        validate(sample(**changes), "INFY", REVENUE, 2025)


def test_incompatible_sources():
    old = sample(fiscal_year=2024, period_end="2024-03-31", year_header="2024", report_id=2, fact_id=2)
    row = calculate_row("INFY", 2025, [sample(), old], {})
    assert row["metrics"]["revenue_change"]["reason"] == "report_mismatch"
    assert row["metrics"]["revenue"]["value"] == "123.45"
    assert calculate_row("INFY", 2025, [old, old], {})["gaps"]["previous_revenue"] == "duplicate_fact"


def test_ranking():
    assert ranking({}, "profit")["leaders"] == []
    assert ranking({"A": D(1)}, "profit")["status"] == "unavailable"
    assert ranking({"B": D(1), "A": D(1)}, "profit")["leaders"] == ["A", "B"]
    values = {"B": D("-0.101"), "A": D("-0.102")}
    assert display(values["B"]) == display(values["A"])
    rank = ranking(values, "margin_change")
    assert rank["leaders"] == ["B"] and "smaller decline" in rank["explanation"]


@pytest.fixture
def database(tmp_path):
    settings = Settings(_env_file=None, database_path=tmp_path / "synthetic.db")
    with connect(settings.database_path) as db:
        initialize(db)
        migrate(db)
        yield TestClient(create_app(settings)), db


def seed(db, amounts=("100", "80", "10", "8", "120", "100", "10", "9")):
    with db:
        for i, code in enumerate(["INFY", "TCS"], 1):
            db.execute("INSERT INTO companies VALUES(?,?,?)", (i, code, code))
            db.execute("""INSERT INTO reports(id,company_id,report_year,source_url,local_key,sha256,active)
                       VALUES(?,?,2025,?,?,?,1)""", (i, i, SOURCES[code][1], code, str(i)*64))
            db.execute("INSERT INTO pages VALUES(?,?,?,NULL,'synthetic')", (i, i, i+3))
            db.execute("INSERT INTO extraction_runs(id,report_id,version,diagnostics) VALUES(?,?,'test','{}')",
                       (i, i))
        for j, amount in enumerate(amounts):
            company = j//4 + 1
            year = 2025 - j%2
            metric, label = (REVENUE, "Revenue from operations") if j%4 < 2 else (PROFIT, "Profit for the year")
            db.execute("""INSERT INTO candidates(id,run_id,report_id,page_id,metric,period_end,
                       raw_label,raw_value,year_header,bbox,header_bbox,unit_header,parsed_value,
                       extraction_status,validation_reason) VALUES(?,?,?,?,?,?,?,?,?,
                       '[1,2,3,4]','[]','INR crore',?,'extracted','ok')""",
                       (j+1, company, company, company, metric, f"{year}-03-31",
                        label, amount or "missing", str(year), amount))
            if amount is not None:
                db.execute("INSERT INTO reviews(candidate_id,decision) VALUES(?,'approve')", (j+1,))


URL = "/api/v1/compare"
QUERY = URL + "?companies=TCS,INFY&fiscal_year="


def test_api(database):
    client, db = database
    assert client.get(QUERY+"2025").json()["status"] == "unavailable"
    seed(db)
    result = client.get(QUERY+"2025").json()
    assert result == client.get(URL, params={"companies": " infy , tcs ", "fiscal_year": 2025}).json()
    assert result["status"] == "complete" and len(result["rankings"]) == 8
    assert result["rankings"]["profit"]["status"] == "tie"
    assert result["rankings"]["revenue"]["leaders"] == ["TCS"]
    assert result["rankings"]["revenue_growth"]["leaders"] == ["INFY"]
    metrics = result["rows"][0]["metrics"]
    assert len(metrics) == 11 and metrics["revenue_growth"]["display"] == "25.00"
    assert metrics["margin_change"]["unit"] == "percentage_points"
    assert set(metrics["margin_change"]["inputs"].values()) == {1, 2, 3, 4}
    assert metrics["net_margin"]["inputs"] == {"profit": 3, "revenue": 1}
    assert metrics["revenue_growth"]["inputs"] == {"revenue": 1, "previous_revenue": 2}
    old = result["citations"]["2"]
    assert old["report_year"] == 2025 and old["pdf_page"] == 4 and old["period_end"] == "2024-03-31"
    partial = client.get(QUERY+"2024").json()
    assert partial["status"] == "partial" and len(partial["citations"]) == 4
    assert partial["rows"][0]["metrics"]["profit_growth"]["reason"] == "missing_previous_value"
    assert client.get(QUERY+"2023").json()["status"] == "unavailable"
    db.execute("UPDATE reports SET active=0 WHERE id=1")
    db.commit()
    assert client.get(QUERY+"2025").json()["rankings"]["revenue"]["leaders"] == []


def test_partial(database):
    client, db = database
    seed(db, ("0", "100", "10", "-2", "10", "0", None, "2"))
    data = client.get(QUERY+"2025").json()
    a, b = [row["metrics"] for row in data["rows"]]
    assert data["status"] == "partial"
    assert a["net_margin"]["reason"] == "zero_denominator"
    assert a["revenue_growth"]["display"] == "-100.00"
    assert a["profit_growth"]["reason"] == "negative_profit_baseline"
    assert a["profit_change"]["value"] == "12"
    assert b["revenue_growth"]["reason"] == "zero_denominator"
    assert b["profit"]["reason"] == "missing_current_value"
    assert data["rankings"]["profit"]["leaders"] == []


@pytest.mark.parametrize("query,status", [
    ("", 422), ("companies=INFY,TCS", 422), ("fiscal_year=2025", 422),
    ("companies=INFY,infy&fiscal_year=2025", 422), ("companies=BAD,TCS&fiscal_year=2025", 404),
    ("companies=INFY,&fiscal_year=2025", 422), ("companies=INFY,TCS&fiscal_year=abc", 422)])
def test_errors(database, query, status):
    client, _ = database
    response = client.get(URL+"?"+query)
    assert response.status_code == status and response.json()["request_id"]


def test_equal_recurring_ratios_with_different_scales(database):
    client, db = database
    seed(db, ("3", "4", "1", "1", "3.000000000000", "4.000000000000", "1.000000000000", "1"))
    result = client.get(QUERY + "2025").json()
    for key in ("net_margin", "margin_change"):
        assert result["rankings"][key]["status"] == "tie"
        assert result["rows"][0]["metrics"][key]["value"] == result["rows"][1]["metrics"][key]["value"]


def test_missing_current_and_negative_revenue(database):
    client, db = database
    seed(db, (None, "12", "1", "2", "-5", "3", "-1", "3"))
    data = client.get(QUERY + "2025").json()
    one, two = data["rows"]
    assert one["gaps"]["revenue"] == "missing_current_value"
    assert two["gaps"]["revenue"] == "negative_revenue"
    assert two["metrics"]["profit_change"]["value"] == "-4"
    assert data["rankings"]["revenue"]["status"] == "unavailable"
    assert data["rankings"]["profit"]["leaders"] == ["INFY"]
