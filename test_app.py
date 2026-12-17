from datetime import datetime

import pytest
from pydantic import ValidationError

from app.main import _database_ok, _fetch_deployments, _success_rate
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
