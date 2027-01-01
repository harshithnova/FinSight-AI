import sqlite3

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.db.connection import connect, probe
from backend.app.main import create_app


@pytest.fixture
def settings(tmp_path):
    return Settings(_env_file=None, database_path=tmp_path / "test.db",
                    frontend_origin="http://localhost:3000", gemini_api_key="")


URL = "/api/v1/health"


def test_health(settings):
    client = TestClient(create_app(settings))
    response = client.get(URL)
    assert response.status_code == 200
    assert response.json() == dict(status="ok", db="ok", fts5=True, agent_configured=False)
    assert URL in client.get("/openapi.json").json()["paths"]


def test_configured(settings):
    configured = Settings(_env_file=None, database_path=settings.database_path,
                          gemini_api_key="test-marker")
    response = TestClient(create_app(configured)).get(URL)
    assert response.json()["agent_configured"] is True
    assert "test-marker" not in response.text


def test_sqlite(settings):
    assert probe(settings.database_path)
    with connect(settings.database_path) as db:
        assert db.execute("PRAGMA foreign_keys").fetchone() == (1,)
        assert db.execute("SELECT name FROM sqlite_schema").fetchall() == []
    with pytest.raises(sqlite3.ProgrammingError):
        db.execute("SELECT 1")


def test_failure_and_recovery(settings):
    client = TestClient(create_app(settings))
    settings.database_path.write_bytes(b"invalid database" * 100)
    response = client.get(URL)
    assert response.status_code == 503
    assert response.json()["code"] == "database_unavailable"
    assert response.json()["request_id"]
    assert str(settings.database_path) not in response.text
    settings.database_path.unlink()
    assert client.get(URL).status_code == 200


def test_no_search(settings, monkeypatch):
    monkeypatch.setattr("backend.app.api.health.probe", lambda path: False)
    result = TestClient(create_app(settings)).get(URL).json()
    assert result["status"] == "degraded" and result["fts5"] is False


def test_cors(settings):
    client = TestClient(create_app(settings))
    for origin in [settings.frontend_origin, "https://example.org"]:
        allowed = origin == settings.frontend_origin
        headers = {"Origin": origin, "Access-Control-Request-Method": "GET"}
        assert client.options(URL, headers=headers).status_code == (200 if allowed else 400)
        assert client.get(URL, headers=headers).headers.get("access-control-allow-origin") == (
            origin if allowed else None
        )
