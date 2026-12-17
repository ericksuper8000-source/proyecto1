import os
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import (
    _database_ok,
    _fetch_deployment,
    _fetch_deployments,
    _insert_deployment,
    _success_rate,
    app,
)
from app.schemas import (
    DeploymentCreate,
    DeploymentResponse,
    HealthResponse,
    PerEnvironmentStats,
    StatsResponse,
)


def test_success_rate_normal():
    assert _success_rate(1, 4) == 25.0


def test_success_rate_all_successful():
    assert _success_rate(3, 3) == 100.0


def test_success_rate_zero_total():
    assert _success_rate(0, 0) == 0.0


def test_success_rate_rounds_to_two_decimals():
    assert _success_rate(1, 3) == 33.33


def test_database_ok_false_without_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert _database_ok() is False


def test_fetch_deployments_none_without_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert _fetch_deployments(limit=10) is None


def test_health_response_model():
    health = HealthResponse(status="ok", database="ok")
    assert health.model_dump() == {"status": "ok", "database": "ok"}


def test_deployment_create_valid_defaults():
    payload = DeploymentCreate(
        version="v1.2.3",
        environment_id=1,
        status="success",
        deployed_by="ci",
    )
    assert payload.version == "v1.2.3"
    assert payload.message is None


@pytest.mark.parametrize("status", ["unknown", "SUCCESS", ""])
def test_deployment_create_rejects_invalid_status(status):
    with pytest.raises(ValidationError):
        DeploymentCreate(
            version="v1.2.3",
            environment_id=1,
            status=status,
            deployed_by="ci",
        )


@pytest.mark.parametrize("version", ["", "a" * 65])
def test_deployment_create_rejects_invalid_version(version):
    with pytest.raises(ValidationError):
        DeploymentCreate(
            version=version,
            environment_id=1,
            status="success",
            deployed_by="ci",
        )


def test_deployment_create_rejects_environment_id_below_one():
    with pytest.raises(ValidationError):
        DeploymentCreate(
            version="v1.2.3",
            environment_id=0,
            status="success",
            deployed_by="ci",
        )


def test_deployment_create_rejects_empty_deployed_by():
    with pytest.raises(ValidationError):
        DeploymentCreate(
            version="v1.2.3",
            environment_id=1,
            status="success",
            deployed_by="",
        )


def test_deployment_response_accepts_database_row():
    row = {
        "id": 7,
        "version": "v1.2.3",
        "environment_id": 2,
        "environment_name": "prod",
        "status": "rollback",
        "message": "bad build",
        "deployed_by": "ci",
        "created_at": datetime(2026, 12, 17, 10, 30),
    }
    deployment = DeploymentResponse.model_validate(row)
    assert deployment.environment_name == "prod"
    assert deployment.created_at == datetime(2026, 12, 17, 10, 30)


def test_stats_response_accepts_per_environment():
    stats = StatsResponse(
        total_deployments=4,
        success_rate=75.0,
        last_deployment_at=datetime(2026, 12, 17, 10, 30),
        per_environment=[
            PerEnvironmentStats(
                environment_id=1,
                environment_name="dev",
                total_deployments=3,
                success_rate=66.67,
            )
        ],
    )
    assert stats.per_environment[0].environment_name == "dev"
    assert stats.success_rate == 75.0


DEPLOYMENT_PAYLOAD = {
    "version": "v1.2.3",
    "environment_id": 1,
    "status": "success",
    "deployed_by": "ci",
}
API_KEY = "test-api-key"


@pytest.fixture
def client(monkeypatch):
    """API client with no database and a known API key for every test."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("API_KEY", API_KEY)
    with TestClient(app) as test_client:
        yield test_client


def test_health_without_database(client):
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "error"}


def test_list_deployments_without_database(client):
    response = client.get("/api/deployments")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "error"}


def test_get_deployment_without_database(client):
    response = client.get("/api/deployments/1")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "error"}


def test_stats_without_database(client):
    response = client.get("/api/stats")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "error"}


def test_timeline_page_without_database(client):
    response = client.get("/")
    assert response.status_code == 503
    assert "The deployment journal is unavailable." in response.text


def test_create_deployment_requires_api_key(client):
    response = client.post("/api/deployments", json=DEPLOYMENT_PAYLOAD)
    assert response.status_code == 401
    assert response.json() == {"detail": "Unauthorized"}


def test_create_deployment_rejects_wrong_api_key(client):
    response = client.post(
        "/api/deployments",
        json=DEPLOYMENT_PAYLOAD,
        headers={"X-API-Key": "wrong-key"},
    )
    assert response.status_code == 401


def test_create_deployment_without_database(client):
    response = client.post(
        "/api/deployments",
        json=DEPLOYMENT_PAYLOAD,
        headers={"X-API-Key": API_KEY},
    )
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "error"}


def test_create_deployment_rejects_invalid_status_via_api(client):
    payload = {**DEPLOYMENT_PAYLOAD, "status": "unknown"}
    response = client.post(
        "/api/deployments",
        json=payload,
        headers={"X-API-Key": API_KEY},
    )
    assert response.status_code == 422


@pytest.mark.parametrize("limit", [0, 201])
def test_list_deployments_rejects_invalid_limit(client, limit):
    response = client.get("/api/deployments", params={"limit": limit})
    assert response.status_code == 422


def test_get_deployment_rejects_zero_id(client):
    response = client.get("/api/deployments/0")
    assert response.status_code == 422


def test_openapi_and_docs_are_public(client):
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert "/health" in paths
    assert "/api/deployments" in paths
    assert "/api/stats" in paths


@pytest.fixture
def db_client(monkeypatch):
    """Client backed by the real PostgreSQL service container from CI."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        pytest.skip("requires DATABASE_URL (PostgreSQL service container)")
    import psycopg

    with psycopg.connect(database_url, connect_timeout=2) as conn:
        conn.execute("TRUNCATE deployments RESTART IDENTITY")
    monkeypatch.setenv("API_KEY", API_KEY)
    with TestClient(app) as test_client:
        yield test_client


def test_health_with_database(db_client):
    response = db_client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_create_and_read_deployment(db_client):
    created = db_client.post(
        "/api/deployments",
        json=DEPLOYMENT_PAYLOAD,
        headers={"X-API-Key": API_KEY},
    )
    assert created.status_code == 201
    row = created.json()
    assert row["version"] == "v1.2.3"
    assert row["environment_name"] == "dev"
    assert row["status"] == "success"

    detail = db_client.get(f"/api/deployments/{row['id']}")
    assert detail.status_code == 200
    assert detail.json()["id"] == row["id"]

    listing = db_client.get("/api/deployments")
    assert listing.status_code == 200
    assert any(item["id"] == row["id"] for item in listing.json())


def test_stats_with_database(db_client):
    db_client.post(
        "/api/deployments",
        json=DEPLOYMENT_PAYLOAD,
        headers={"X-API-Key": API_KEY},
    )
    response = db_client.get("/api/stats")
    assert response.status_code == 200
    body = response.json()
    assert body["total_deployments"] == 1
    assert body["success_rate"] == 100.0
    assert {entry["environment_name"] for entry in body["per_environment"]} == {
        "dev",
        "prod",
    }


def test_timeline_page_with_database(db_client):
    db_client.post(
        "/api/deployments",
        json=DEPLOYMENT_PAYLOAD,
        headers={"X-API-Key": API_KEY},
    )
    response = db_client.get("/")
    assert response.status_code == 200
    assert "v1.2.3" in response.text


def test_create_rejects_unknown_environment(db_client):
    payload = {**DEPLOYMENT_PAYLOAD, "environment_id": 999}
    response = db_client.post(
        "/api/deployments",
        json=payload,
        headers={"X-API-Key": API_KEY},
    )
    assert response.status_code == 422
    assert response.json() == {"detail": "environment_id does not exist"}


DEPLOYMENT_ROW = {
    "id": 1,
    "version": "v1.2.3",
    "environment_id": 1,
    "environment_name": "dev",
    "status": "success",
    "message": None,
    "deployed_by": "ci",
    "created_at": datetime(2026, 12, 17, 10, 30),
}
STATS_TOTAL_ROW = {
    "total_deployments": 1,
    "successful_deployments": 1,
    "last_deployment_at": datetime(2026, 12, 17, 10, 30),
}
STATS_ENV_ROW = {
    "environment_id": 1,
    "environment_name": "dev",
    "total_deployments": 1,
    "successful_deployments": 1,
}


class FakeCursor:
    def __init__(self, one=None, all_rows=None, one_sequence=None):
        self.one = one
        self.all_rows = all_rows or []
        self.one_sequence = list(one_sequence or [])

    def execute(self, query, params=None):
        self.query = query

    def fetchone(self):
        if self.one_sequence:
            return self.one_sequence.pop(0)
        return self.one

    def fetchall(self):
        return self.all_rows

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeConnection:
    def __init__(self, cursor):
        self.cursor_obj = cursor

    def execute(self, query, params=None):
        return None

    def cursor(self, row_factory=None):
        return self.cursor_obj

    def commit(self):
        return None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def fake_connect(cursor):
    def connect(*args, **kwargs):
        return FakeConnection(cursor)

    return connect


@pytest.fixture
def fake_db(monkeypatch):
    import psycopg

    monkeypatch.setenv("DATABASE_URL", "postgresql://fake/fake")
    monkeypatch.setattr(
        psycopg,
        "connect",
        fake_connect(FakeCursor(one=DEPLOYMENT_ROW, all_rows=[DEPLOYMENT_ROW])),
    )


@pytest.fixture
def fake_api_client(fake_db, monkeypatch):
    monkeypatch.setenv("API_KEY", API_KEY)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def stats_api_client(monkeypatch):
    import psycopg

    monkeypatch.setenv("DATABASE_URL", "postgresql://fake/fake")
    monkeypatch.setenv("API_KEY", API_KEY)
    cursor = FakeCursor(one=STATS_TOTAL_ROW, all_rows=[STATS_ENV_ROW])
    monkeypatch.setattr(psycopg, "connect", fake_connect(cursor))
    with TestClient(app) as test_client:
        yield test_client


def test_database_ok_true_with_fake_db(fake_db):
    assert _database_ok() is True


def test_fetch_deployments_success_with_fake_db(fake_db):
    result = _fetch_deployments(limit=10)
    assert result[0].version == "v1.2.3"


def test_fetch_deployment_success_with_fake_db(fake_db):
    assert _fetch_deployment(1).id == 1


def test_fetch_deployment_not_found(monkeypatch):
    import psycopg

    monkeypatch.setenv("DATABASE_URL", "postgresql://fake/fake")
    monkeypatch.setattr(psycopg, "connect", fake_connect(FakeCursor(one=None)))
    assert _fetch_deployment(999) == "not_found"


def test_insert_deployment_success(monkeypatch):
    import psycopg

    monkeypatch.setenv("DATABASE_URL", "postgresql://fake/fake")
    cursor = FakeCursor(one_sequence=[{"ok": 1}, DEPLOYMENT_ROW])
    monkeypatch.setattr(psycopg, "connect", fake_connect(cursor))
    assert _insert_deployment(DeploymentCreate(**DEPLOYMENT_PAYLOAD)).id == 1


def test_insert_deployment_invalid_environment(monkeypatch):
    import psycopg

    monkeypatch.setenv("DATABASE_URL", "postgresql://fake/fake")
    monkeypatch.setattr(
        psycopg, "connect", fake_connect(FakeCursor(one_sequence=[None]))
    )
    assert _insert_deployment(DeploymentCreate(**DEPLOYMENT_PAYLOAD)) == (
        "invalid_environment"
    )


def test_fetch_stats_success(stats_api_client):
    response = stats_api_client.get("/api/stats")
    assert response.status_code == 200
    assert response.json()["success_rate"] == 100.0


def test_health_ok_with_fake_db(fake_api_client):
    response = fake_api_client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_api_success_paths_with_fake_db(fake_api_client):
    listing = fake_api_client.get("/api/deployments")
    assert listing.status_code == 200
    assert listing.json()[0]["version"] == "v1.2.3"

    detail = fake_api_client.get("/api/deployments/1")
    assert detail.status_code == 200

    created = fake_api_client.post(
        "/api/deployments",
        json=DEPLOYMENT_PAYLOAD,
        headers={"X-API-Key": API_KEY},
    )
    assert created.status_code == 201


def test_timeline_page_with_fake_db(fake_api_client):
    response = fake_api_client.get("/")
    assert response.status_code == 200
    assert "v1.2.3" in response.text


def test_create_deployment_db_failure_is_503(monkeypatch):
    import psycopg

    def broken_connect(*args, **kwargs):
        raise OSError("db down")

    monkeypatch.setenv("DATABASE_URL", "postgresql://fake/fake")
    monkeypatch.setenv("API_KEY", API_KEY)
    monkeypatch.setattr(psycopg, "connect", broken_connect)
    with TestClient(app) as test_client:
        response = test_client.post(
            "/api/deployments",
            json=DEPLOYMENT_PAYLOAD,
            headers={"X-API-Key": API_KEY},
        )
    assert response.status_code == 503
