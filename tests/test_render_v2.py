import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import v2_main
from app.config import get_settings
from app.db.database import Base, get_db


@pytest.fixture
def service(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    key = secrets.token_urlsafe(32)
    monkeypatch.setenv("API_KEY", key)
    monkeypatch.setattr(get_settings(), "api_key", key)
    monkeypatch.setattr(v2_main, "engine", engine)

    def test_db():
        with Session(engine) as session:
            yield session

    monkeypatch.setitem(v2_main.app.dependency_overrides, get_db, test_db)
    with TestClient(v2_main.app) as client:
        yield client, {"X-API-Key": key}


@pytest.mark.parametrize("key", [None, " ", "dev-nft-rent-key", "change-me-to-a-secure-random-key"])
def test_render_rejects_unsafe_configuration(monkeypatch, key):
    if key is None:
        monkeypatch.delenv("API_KEY", raising=False)
    else:
        monkeypatch.setenv("API_KEY", key)
        monkeypatch.setattr(get_settings(), "api_key", key)
    with pytest.raises(RuntimeError, match="API_KEY"):
        with TestClient(v2_main.app):
            pytest.fail("Service accepted an unsafe key")


def test_render_surface(service):
    client, headers = service
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/v2").json()["version"] == "v2"
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths) == {"/health", "/api/v2", "/api/v2/chains", "/api/v2/listings"}
    assert client.post("/api/v1/rentals/confirm", headers=headers).status_code == 404
    assert client.post("/api/v2/listings", headers=headers).status_code == 405
    for path in ("/api/v2/chains", "/api/v2/listings"):
        assert client.get(path).status_code == 401
        assert client.get(path, headers={"X-API-Key": "wrong"}).status_code == 401
        assert client.get(path, headers=headers).status_code == 200
    assert len(client.get("/api/v2/chains", headers=headers).json()["chains"]) == 4
    assert client.get("/api/v2/listings?limit=101", headers=headers).status_code == 422
    assert client.get("/api/v2/listings?limit=2&offset=1", headers=headers).json() == {
        "version": "v2", "total": 0, "limit": 2, "offset": 1, "items": []
    }


def test_health_reports_database_failure(service):
    client, _ = service
    Base.metadata.drop_all(v2_main.engine)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
