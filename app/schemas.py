from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    database: str


class DeploymentResponse(BaseModel):
    id: int
    version: str
    environment_id: int
    environment_name: str
    status: str
    message: str | None
    deployed_by: str
    created_at: datetime


class DeploymentCreate(BaseModel):
    version: str = Field(min_length=1, max_length=64)
    environment_id: int = Field(ge=1)
    status: Literal["success", "failed", "rollback"]
    message: str | None = None
    deployed_by: str = Field(min_length=1, max_length=100)


class PerEnvironmentStats(BaseModel):
    environment_id: int
    environment_name: str
    total_deployments: int
    success_rate: float


class StatsResponse(BaseModel):
    total_deployments: int
    success_rate: float
    last_deployment_at: datetime | None
    per_environment: list[PerEnvironmentStats]
