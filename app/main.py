import os
from hmac import compare_digest

from fastapi import FastAPI, Header, Path, Query, Request
from fastapi.responses import JSONResponse

from app.schemas import (
    DeploymentCreate,
    DeploymentResponse,
    HealthResponse,
    PerEnvironmentStats,
    StatsResponse,
)

app = FastAPI(title="Deploy Journal")


def _database_ok() -> bool:
    """True only if DATABASE_URL is set and PostgreSQL answers SELECT 1."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        return False
    try:
        import psycopg

        with psycopg.connect(database_url, connect_timeout=2) as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:
        return False


@app.get("/health", response_model=HealthResponse)
def health():
    if _database_ok():
        return HealthResponse(status="ok", database="ok")
    body = HealthResponse(status="error", database="error")
    return JSONResponse(status_code=503, content=body.model_dump())


def _fetch_deployments(limit: int) -> list[DeploymentResponse] | None:
    """Newest deployments first, or None if the database is unavailable."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        return None
    try:
        import psycopg
        from psycopg.rows import dict_row

        query = """
            SELECT
                d.id,
                d.version,
                d.environment_id,
                e.name AS environment_name,
                d.status,
                d.message,
                d.deployed_by,
                d.created_at
            FROM deployments d
            JOIN environments e ON e.id = d.environment_id
            ORDER BY d.created_at DESC, d.id DESC
            LIMIT %s
        """
        with psycopg.connect(database_url, connect_timeout=2) as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(query, (limit,))
                rows = cur.fetchall()
        return [DeploymentResponse.model_validate(row) for row in rows]
    except Exception:
        return None


@app.get("/api/deployments", response_model=list[DeploymentResponse])
def list_deployments(limit: int = Query(default=50, ge=1, le=200)):
    deployments = _fetch_deployments(limit)
    if deployments is None:
        body = HealthResponse(status="error", database="error")
        return JSONResponse(status_code=503, content=body.model_dump())
    return deployments


def _fetch_deployment(deployment_id: int) -> DeploymentResponse | str | None:
    """One deployment by id.

    Returns the row, "not_found" if it does not exist, or None if the
    database is unavailable.
    """
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        return None
    try:
        import psycopg
        from psycopg.rows import dict_row

        query = """
            SELECT
                d.id,
                d.version,
                d.environment_id,
                e.name AS environment_name,
                d.status,
                d.message,
                d.deployed_by,
                d.created_at
            FROM deployments d
            JOIN environments e ON e.id = d.environment_id
            WHERE d.id = %s
        """
        with psycopg.connect(database_url, connect_timeout=2) as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(query, (deployment_id,))
                row = cur.fetchone()
        if row is None:
            return "not_found"
        return DeploymentResponse.model_validate(row)
    except Exception:
        return None


@app.get("/api/deployments/{deployment_id}", response_model=DeploymentResponse)
def get_deployment(deployment_id: int = Path(ge=1)):
    deployment = _fetch_deployment(deployment_id)
    if deployment == "not_found":
        return JSONResponse(
            status_code=404,
            content={"detail": "deployment not found"},
        )
    if deployment is None:
        body = HealthResponse(status="error", database="error")
        return JSONResponse(status_code=503, content=body.model_dump())
    return deployment


def _insert_deployment(payload: DeploymentCreate) -> DeploymentResponse | str | None:
    """Insert one deployment.

    Returns the created row, "invalid_environment" if the environment does
    not exist, or None if the database is unavailable.
    """
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        return None
    try:
        import psycopg
        from psycopg.rows import dict_row

        query = """
            WITH inserted AS (
                INSERT INTO deployments
                    (version, environment_id, status, message, deployed_by)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING *
            )
            SELECT
                i.id,
                i.version,
                i.environment_id,
                e.name AS environment_name,
                i.status,
                i.message,
                i.deployed_by,
                i.created_at
            FROM inserted i
            JOIN environments e ON e.id = i.environment_id
        """
        with psycopg.connect(database_url, connect_timeout=2) as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT 1 FROM environments WHERE id = %s",
                    (payload.environment_id,),
                )
                if cur.fetchone() is None:
                    return "invalid_environment"
                cur.execute(
                    query,
                    (
                        payload.version,
                        payload.environment_id,
                        payload.status,
                        payload.message,
                        payload.deployed_by,
                    ),
                )
                row = cur.fetchone()
            conn.commit()
        return DeploymentResponse.model_validate(row)
    except Exception:
        return None


@app.post(
    "/api/deployments",
    response_model=DeploymentResponse,
    status_code=201,
)
def create_deployment(
    payload: DeploymentCreate,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
):
    expected_api_key = os.getenv("API_KEY")
    if (
        not expected_api_key
        or not x_api_key
        or not compare_digest(x_api_key, expected_api_key)
    ):
        return JSONResponse(status_code=401, content={"detail": "Unauthorized"})

    created = _insert_deployment(payload)
    if created == "invalid_environment":
        return JSONResponse(
            status_code=422,
            content={"detail": "environment_id does not exist"},
        )
    if created is None:
        body = HealthResponse(status="error", database="error")
        return JSONResponse(status_code=503, content=body.model_dump())
    return created


def _success_rate(successful: int, total: int) -> float:
    return round(successful / total * 100, 2) if total else 0.0


def _fetch_stats() -> StatsResponse | None:
    """Totals and per-environment breakdown, or None if the DB is unavailable."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        return None
    try:
        import psycopg
        from psycopg.rows import dict_row

        totals_query = """
            SELECT
                COUNT(*) AS total_deployments,
                COUNT(*) FILTER (WHERE status = 'success')
                    AS successful_deployments,
                MAX(created_at) AS last_deployment_at
            FROM deployments
        """
        per_environment_query = """
            SELECT
                e.id AS environment_id,
                e.name AS environment_name,
                COUNT(d.id) AS total_deployments,
                COUNT(d.id) FILTER (WHERE d.status = 'success')
                    AS successful_deployments
            FROM environments e
            LEFT JOIN deployments d ON d.environment_id = e.id
            GROUP BY e.id, e.name
            ORDER BY e.id
        """
        with psycopg.connect(database_url, connect_timeout=2) as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(totals_query)
                totals = cur.fetchone()
                if totals is None:
                    return None
                cur.execute(per_environment_query)
                per_environment_rows = cur.fetchall()

        return StatsResponse(
            total_deployments=totals["total_deployments"],
            success_rate=_success_rate(
                totals["successful_deployments"],
                totals["total_deployments"],
            ),
            last_deployment_at=totals["last_deployment_at"],
            per_environment=[
                PerEnvironmentStats(
                    environment_id=row["environment_id"],
                    environment_name=row["environment_name"],
                    total_deployments=row["total_deployments"],
                    success_rate=_success_rate(
                        row["successful_deployments"],
                        row["total_deployments"],
                    ),
                )
                for row in per_environment_rows
            ],
        )
    except Exception:
        return None


@app.get("/api/stats", response_model=StatsResponse)
def get_stats():
    stats = _fetch_stats()
    if stats is None:
        body = HealthResponse(status="error", database="error")
        return JSONResponse(status_code=503, content=body.model_dump())
    return stats


_templates = None


def _get_templates():
    """Lazily create the Jinja2 templates instance.

    jinja2 is not installed yet (Session 4); importing fastapi.templating
    requires jinja2, so the instance is created on first use of the route.
    """
    global _templates
    if _templates is None:
        from fastapi.templating import Jinja2Templates

        template_dir = os.path.join(os.path.dirname(__file__), "templates")
        _templates = Jinja2Templates(directory=template_dir)
    return _templates


@app.get("/")
def timeline_page(request: Request):
    # The timeline shows the most recent deployments (200 = max of the list endpoint).
    deployments = _fetch_deployments(limit=200)
    templates = _get_templates()
    if deployments is None:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={"database_error": True, "deployments": None},
            status_code=503,
        )
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"database_error": False, "deployments": deployments},
    )
