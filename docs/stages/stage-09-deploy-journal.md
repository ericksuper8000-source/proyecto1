# Stage 09 — Deploy Journal: Product, FastAPI, PostgreSQL & CI/CD v2

> **Phase:** Phase 9 — Deploy Journal (product-first)
> **Estimated duration:** 6–8 sessions
> **Status:** ✅ Complete — all 8 sessions (2026-12-18: Session 8 product demo evidence;
> deployment loop closed on the published multi-arch image `e0374c6c`; timeline screenshot
> captured; release `v1.1.0` verified in GitHub Actions run #163)
> **Prerequisites:** Phases 0–8 complete. **ADR-0015** (product), **ADR-0016**
> (product-first derivation), ADR-0010 (multi-arch), ADR-0017 (PostgreSQL),
> ADR-0018 (database operation model), ADR-0013 (CI/CD v2), ADR-0008 (why the
> app comes before deployment).

---

## Objective

Build the **product first**: Deploy Journal, a small deployment-history service
(Python + FastAPI + PostgreSQL) with a `/health` endpoint, tests, a container, and the
upgraded CI/CD v2 gates — deriving every stack choice and pipeline element from the
product's requirements (ADR-0016). **No server is touched in this stage.**

## Scenario (real world)

The team says: *"We need something we can actually ship and operate. It must record
every deployment we make, show the history, and tell us if it's alive. And the pipeline
must be built around this product — not the other way around."*

## Concepts (why first)

- **Product-first (ADR-0016):** scope → behaviors → data → API contract → stack →
  dependencies → tests → tooling → container → pipeline. No tool enters without a
  requirement or risk it addresses.
- **Data model:** `environments` and `deployments`; why each column, index and FK exists.
  The data defines the API.
- **`/health` with a DB check:** the endpoint later phases depend on — Nginx, CD
  post-deploy gate, Uptime Kuma, monitoring.
- **API key on writes:** the pipeline writes to the journal; the endpoint must be
  protected. Secret in CI + server `.env` (ADR-0013).
- **Config harmony:** Black 88 vs Flake8 79 — one `pyproject.toml`.
- **Pinned tooling:** `requirements-dev.txt` makes CI reproducible.
- **Multi-arch (ADR-0010):** buildx/QEMU for amd64+arm64 — required by the free ARM VPS.
- **Smoke test:** running the image and curling `/health` proves runtime, not just build.
- **Supply chain:** Trivy, Dependabot, gitleaks, pre-commit — each mitigates a named risk.

## Checklist

### Session 1 — Data model

- [x] PostgreSQL schema defined in `schema.sql`: `environments(id, name)` seeded dev/prod;
      `deployments(id, version, environment_id FK, status ENUM, message, deployed_by,
      created_at)` with indexes — **executed against PostgreSQL via Compose init**
      (Session 5; volume `postgres_data`, 2026-12-17; still present for Session 8 demo)
- [x] Init script (SQL) + explain every column/index/FK (2026-12-16 session-log entry)
- [x] `schema.sql` versioned; applied locally by Compose init (`./schema.sql` mounted
      read-only into `/docker-entrypoint-initdb.d/001-schema.sql`, runs on an empty
      volume; ADR-0018) — committed with Session 5

### Session 2 — API contract

- [x] FastAPI app + uvicorn; `GET /health` (returns DB status) — implemented in
      `app/main.py`; verified live against PostgreSQL via Compose: `GET /health` →
      200 `{"status":"ok","database":"ok"}` (2026-12-17/18)
- [x] `POST /api/deployments` (X-API-Key), `GET /api/deployments` (limit/filter),
      `GET /api/deployments/{id}`, `GET /api/stats` — implemented in `app/main.py`
      + `app/schemas.py`; verified live via Compose (2026-12-17/18), including
      `POST` → 201 with `X-API-Key` and 401 without it
- [x] Pydantic models/validation; `/docs` OpenAPI visible — models in
      `app/schemas.py`; Swagger UI at `/docs` screenshot 2026-12-18
      (`screenshots/stage-09/session-8/10-openapi-docs.png`; `/openapi.json` lists
      all 6 paths); `POST` validation → 422 verified in tests
- [x] `GET /` timeline page (Jinja2 or static HTML + fetch); no frontend framework
      — server-rendered Jinja2 template `app/templates/index.html`; live deployment
      row rendered 2026-12-18 (screenshot `06-timeline-page.png`); no frontend
      framework kept

### Session 3 — Tests

- [x] Unit tests for stats/logic — `test_app.py` (17 tests: `_success_rate`,
      no-DB helpers, `HealthResponse`/`DeploymentResponse`/`StatsResponse` and
      `DeploymentCreate` validation); `pytest -q` → 21 passed together with the
      4 existing `test_principal.py` tests (2026-12-17)
- [x] API tests with `TestClient` (httpx) — 13 tests in `test_app.py` covering the
      no-DB paths (503/401/422), validation and public OpenAPI/docs; `pytest -q`
      → 34 passed locally (2026-12-17)
- [x] **PostgreSQL service container in CI** for integration tests — `postgres:16`
      in the `test` job of both pipelines, `schema.sql` applied before `pytest`,
      5 integration tests using a real DB (2026-12-17; skipped locally without
      `DATABASE_URL`, they run in CI)
- [x] Coverage gate ≥ 80 % on app code (`pytest-cov==7.1.0`) — both CI pipelines
      run `pytest --cov=app --cov-report=term-missing --cov-fail-under=80`;
      local result: **93,75 %** (app/main.py 92 %, app/schemas.py 100 %),
      45 passed + 5 skipped (2026-12-17)

### Session 4 — Stack & tooling derivation

- [x] `requirements.txt` (runtime: fastapi, uvicorn, psycopg[binary], jinja2, pydantic) vs
      `requirements-dev.txt` (pinned: pytest, httpx, coverage, ruff, black, flake8, mypy,
      bandit, pip-audit, pre-commit; gitleaks noted as Go binary, not pip)
      — implemented with pinned versions; tools installed from these files; gitleaks
      documented as a separate (free) binary in CI
- [x] `pyproject.toml`: Black 88 / Flake8 88 + E203,W503 (in `.flake8`, since flake8
      does not read pyproject.toml) / Ruff (E4,E7,E9,F selection) / MyPy —
      configured; mypy passes after adding a `totals is None` guard in
      `_fetch_stats`; full type-hint annotation of the app code remains a
      follow-up (the existing signatures are partially annotated)
- [x] `.env.example` committed; `.env` ignored; `X-API-Key` value documented as secret
      — `.env.example` created (`.gitignore` keeps `.env` ignored)

### Session 5 — Container & local stack

- [x] Dockerfile v2: non-root USER, HEALTHCHECK, EXPOSE 8000, pinned base digest
      (`python:3.11-slim@sha256:703284…`; runs `uvicorn app.main:app` on 8000)
- [x] `docker-compose.yml`: app + PostgreSQL (named volume, `schema.sql` applied
      on empty volume, DB port internal only, app waits for DB healthy)
- [x] `docker compose up -d` → `curl localhost:8000/health` → **200**
      `{"status":"ok","database":"ok"}` (2026-12-17; both services `(healthy)`;
      real POST/list/stats/timeline smoke test passed)

### Session 6 — CI/CD v2 (ADR-0013)

- [x] Docker job gated to `push` (develop) + `tags`; `:latest` only from tags
      — `if: github.event_name == 'push'`; SHA tag pushed from `develop` and tags,
      `latest` only on `v*` tags; never from PRs (2026-12-18, runs #156 + #157)
- [x] Smoke-test job: build → run → curl `/health` → 200 — image built in `docker`
      job; `smoke-test` pulls the SHA image, runs it with `postgres:16` service and
      `schema.sql`, `curl /health` → HTTP 200 (run #157 on tag `v1.0.1`)
- [x] pip cache; `permissions:`; `concurrency`; `timeout-minutes` — `setup-python`
      `cache: pip`; `contents: read` (docker adds `packages: write`); one concurrent
      run per ref; 10/15/15/30/15 min job timeouts
- [x] Trivy image scan (fail HIGH/CRITICAL); Dependabot config; gitleaks; pre-commit
      — `aquasecurity/trivy-action@v0.36.0` fails on fixable HIGH/CRITICAL
      (`ignore-unfixed: true`; `.trivyignore` documents CVE-2025-47273 vendored in
      pip metadata); Dockerfile applies Debian security upgrades + upgrades
      pip/setuptools/wheel; Dependabot weekly (github-actions/pip/docker); gitleaks
      v8.30.1 full-history scan; local `.pre-commit-config.yaml` hooks
      (black/flake8/ruff/mypy/bandit/pip-audit)

### Session 7 — Multi-arch & publish

- [x] buildx + QEMU: `linux/amd64,linux/arm64`; manifest pushed to the 3 registries
      — `docker/setup-qemu-action@v3` + `docker/setup-buildx-action@v3`; local
      `amd64` `--load` for the Trivy gate, then `docker buildx build --platform
      linux/amd64,linux/arm64 --push` to Docker Hub, GHCR and GitLab Registry
      (SHA tags always; `latest` only on `v*` tags). Runs #162 (`develop`) and
      #163 (tag `v1.1.0`) all green; `smoke-test` pulled the amd64 variant and
      `/health` → 200.
- [x] `docker manifest inspect` shows both platforms (evidence) — 2026-12-18,
      `erickdev8/mi-app:e0374c6c` and `:latest` (same manifest-list digest
      `sha256:235effa4…`): `linux/amd64 sha256:5e7cc446…` and
      `linux/arm64 sha256:7da80ffb…` (plus buildx provenance attestations with
      `unknown/unknown` platform, expected); CI step also runs
      `docker manifest inspect` after publishing.

### Session 8 — Product demo evidence

- [x] Timeline page renders recorded deployments (screenshot/GIF) — 2026-12-18:
      `http://localhost:8000/` rendered deployment `e0374c6c` (id 2, `dev`,
      `success`, `deployed_by=local-compose-demo`); screenshot
      `screenshots/stage-09/session-8/06-timeline-page.png` (HTML saved as
      `05-timeline-page.html`)
- [x] Pipeline-published image deployed locally via Compose and recorded (the loop)
      — added optional `image:` tag selector (`IMAGE_TAG`, default `local`) to
      `docker-compose.yml` + `.env.example`; pulled the published
      `erickdev8/mi-app:e0374c6c` (manifest `sha256:235effa4…`, runner `amd64`
      variant `sha256:5e7cc446…`), `docker compose up -d --no-build` → both
      services healthy, `/health` → 200; `POST /api/deployments` with `X-API-Key`
      → **201** (id 2); no key → **401**; list/detail/stats/timeline all show it.
      Outputs in `screenshots/stage-09/session-8/01…04`, `07–12`
- [x] Mentor Questions answered (reference answers in Report); session log;
      execution-plan updated; memory synced — 2026-12-18

---

## Mentor Questions

1. Why does the product define the stack and the pipeline (ADR-0016)? Give one example.
2. Who consumes `/health`, and what happens if it lies?
3. Why is the API key on the write endpoint, and where does it live?
4. Why do Black and Flake8 conflict by default, and how does `pyproject.toml` fix it?
5. What does the smoke test prove that `docker build` does not?
6. Why do we need arm64 images (ADR-0010)?
7. What does each supply-chain tool protect: Trivy, Dependabot, gitleaks, pre-commit?

### Reference answers (recorded 2026-12-18)

1. **Product → stack → pipeline.** The product first fixes what must be stored and
   served: deployment history (rows + stats) → relational DB (PostgreSQL) and a
   small HTTP API (FastAPI + Pydantic + psycopg) with a server-rendered timeline
   (Jinja2). Example: `/health` must check the DB, so it becomes the smoke-test
   gate, the container healthcheck, the future CD check and the monitoring target;
   the write endpoint needs a secret, so `X-API-Key` exists in CI/app env; the
   free ARM VPS path requires `arm64`, so the pipeline builds multi-arch. Every
   job/tool traces to a product need or a named risk (supply chain, secrets,
   drift), never to fashion.
2. **`/health` consumers.** Compose/Docker `HEALTHCHECK`; the CI `smoke-test`
   job; later the CD post-deploy gate, Nginx/uptime checks and Uptime Kuma
   alerts. If it lied (said `ok` while PostgreSQL is down), containers would look
   healthy while broken, a bad deploy would pass CD, and monitoring would stay
   silent — hence `_database_ok()` runs `SELECT 1` and returns **503**
   `{"status":"error","database":"error"}` on failure.
3. **Write API key.** Reads (timeline, list, stats) are public and harmless to
   expose; `POST /api/deployments` mutates the journal, so without auth anyone
   could forge/spam deployment history. The key is sent as `X-API-Key` and
   compared with `hmac.compare_digest` (constant-time). It never lives in Git:
   `.env` is gitignored (`.env.example` only shows a placeholder), CI takes it
   from platform secrets, and the app container receives it as an environment
   variable. Verified: no key → 401, valid key → 201.
4. **Black vs Flake8.** By default Black formats at 88 columns and writes slice
   spacing such as `x[a + 1 : b]`; Flake8 defaults to 79 columns and its rules
   flag E203 (whitespace before `:`) and W503 (line break before a binary
   operator) — so Black's output can fail Flake8. Harmonized here: Black
   `line-length = 88` in `pyproject.toml`; `.flake8` uses `max-line-length = 88`
   and `extend-ignore = E203,W503` (Flake8 does not read `pyproject.toml`);
   `pyproject.toml` also configures Ruff (`E4,E7,E9,F`) and MyPy.
5. **Smoke test vs `docker build`.** `docker build` only proves the Dockerfile
   layers were built and an image exists; it never starts the app. `smoke-test`
   pulls the published SHA image, starts PostgreSQL 16 with `schema.sql`, runs
   the container with `DATABASE_URL`/`API_KEY`, and requires
   `GET /health` → 200 `{"status":"ok","database":"ok"}` (2026-12-18: runs #157
   and #163 passed on tags). That proves the artifact starts, connects to its
   database with the schema applied, and answers.
6. **Why arm64.** The target free/owned VPS path includes ARM64 (Oracle
   A1.Flex is ARM); the owned Hetzner server was verified as `x86_64` on 2026-12-19
   (Stage 10 Session 0), so it uses the amd64 variant. The GitHub runner builds `amd64`
   only; an `amd64`-only image would fail on an ARM host with `exec format error`.
   Buildx + QEMU publishes one manifest
   list with `linux/amd64` and `linux/arm64` children under the same tag, and
   `docker pull` picks the host's architecture. Verified for `e0374c6c` and
   `latest` (same digest `sha256:235effa4…`).
7. **Supply-chain tools.** **Trivy** scans the built image (OS packages + app
   dependencies) for known CVEs and fails fixable HIGH/CRITICAL (`ignore-unfixed`
   + documented `.trivyignore`); **Dependabot** opens weekly PRs to update
   outdated/vulnerable GitHub Actions, pip packages and Docker base images;
   **gitleaks** scans the full Git history for leaked secrets before they reach
   the public; **pre-commit** runs local hooks (black/flake8/ruff/mypy/bandit/
   pip-audit) before a commit, catching issues earlier — CI remains the
   authoritative gate.

## Report (student fills after the session)

### What I did

- 2026-12-16: Session 2 — API contract implemented in `app/main.py` +
  `app/schemas.py` (all 6 endpoints: `GET /health`, `GET /api/deployments`,
  `POST /api/deployments` with `X-API-Key`, `GET /api/deployments/{id}`,
  `GET /api/stats`) and the public timeline page
  `app/templates/index.html` (server-rendered Jinja2, no frontend framework).
  Logic verified with stub modules (deps not installed yet); template render
  checked with a temporary jinja2 install. Real execution pending Sessions 4–5.
- 2026-12-16: Session 4 — stack & tooling derived: `requirements.txt` (runtime:
  fastapi, uvicorn, psycopg[binary], jinja2, pydantic; pinned) and
  `requirements-dev.txt` (pinned: pytest, httpx, coverage, ruff, black, flake8,
  mypy, bandit, pip-audit, pre-commit; gitleaks noted as Go binary), `pyproject.toml`
  (Black 88 / Ruff E4,E7,E9,F selection / MyPy) + `.flake8` (max-line-length 88,
  ignore E203/W503), `.env.example` (DATABASE_URL + API_KEY documented as
  secret). Dependencies installed from these files; `black --check`, `flake8`,
  `ruff check` and `mypy` pass on the repo; real DB execution still pending
  Session 5.
- 2026-12-16: created `schema.sql` (PostgreSQL baseline, Session 1 part 1):
  `environments` (`id` IDENTITY PK, `name` VARCHAR(50) NOT NULL UNIQUE) + seed
  `INSERT dev/prod`; `deployment_status` ENUM (`success`/`failed`/`rollback`);
  `deployments` (`version` NOT NULL, `environment_id` FK → `environments(id)`,
  `status`, optional `message`, `deployed_by` NOT NULL, `created_at` DEFAULT
  CURRENT_TIMESTAMP); indexes on `deployments(environment_id)` and
  `deployments(created_at)`.
- Recorded **ADR-0018** (database operation model): versioned baseline applied
  on an empty volume, official PostgreSQL image + named volume + internal-only
  networking, least-privilege app role/secrets off-Git, nightly encrypted
  `pg_dump` off-server (Phase 13) with a timed restore drill; no HA/managed DB
  in the MVP (accepted risk, RPO ~24 h until WAL/PITR ever justified).
- Not done yet: the SQL has **not** been executed against PostgreSQL, no Compose
  service exists yet (Session 5), and nothing had been committed/pushed before
  this session. The API contract (Session 2) is implemented in code, but not
  executed either (deps install in Session 4; PostgreSQL in Session 5). Session 4
  files (requirements, pyproject, .flake8, .env.example) are in place.
- 2026-12-17: Session 3 (first block) — created `test_app.py` with 17 unit tests
  for the pure logic and Pydantic contracts of the Deploy Journal app, and added
  the new test file to the Bandit exclusion in both pipelines. Verified:
  `pytest -q` → 21 passed; Black/Flake8/Ruff/Bandit clean; MyPy clean locally
  with `--ignore-missing-imports` (psycopg is installed in CI from
  `requirements.txt`). The coverage gate was closed in the third block below.
- 2026-12-17 (integration close) — `develop` (`a50685b`) was merged into the
  main branch `master` (`a518bed`) on both remotes after reconciling the two
  mirrored `master` histories (`d8cd970`). `git diff develop master` = 0
  (identical content); all gates green on the merged tree. Active branch:
  `develop`.
- 2026-12-17: Session 3 (second block) — added 13 API tests with `TestClient`
  (no-DB paths, auth, validation, OpenAPI) and a `postgres:16` service container
  to the `test` job in both pipelines, with `schema.sql` applied before `pytest`.
  Added 5 real-DB integration tests (health, create/list/detail, stats,
  timeline, invalid environment) behind a fixture that skips locally when
  `DATABASE_URL` is absent. Local verification: `pytest -q` → 34 passed,
  5 skipped; Black/Flake8/Ruff/Bandit/MyPy clean; both CI YAMLs parse.
- 2026-12-17: Session 3 (third block, close) — added `pytest-cov==7.1.0`, fake-DB
  unit tests to cover the DB paths locally, and the `--cov-fail-under=80` gate in
  both pipelines. Verified **45 passed, 5 skipped, 93,75 % coverage** (gate
  reached); Black/Flake8/Ruff/MyPy/Bandit/pip-audit clean; `.coverage` ignored.
  `develop` (`a9c11d6`) was pushed to both remotes and merged into `master`
  (`81cf890`), also pushed to both; `git diff develop master` = 0.
- 2026-12-17: Session 5 (first two blocks) — rewrote `Dockerfile` to serve the
  real app (`uvicorn app.main:app` on 8000) with a digest-pinned base, non-root
  `USER`, `EXPOSE 8000` and a `HEALTHCHECK`; rewrote `docker-compose.yml` as
  `app` + `postgres:16`, named volume, `schema.sql` init on an empty volume and
  no DB port published. Watchtower was removed from this product stack: local
  dev builds with `build: .` and production CD will be pipeline-driven
  (ADR-0013). Updated `.env.example` with the local Compose variables.
  `docker compose config` validated the file. After Docker Desktop was started,
  `docker compose up -d` ran cleanly: both services `(healthy)`, `GET /health`
  → 200 `{"status":"ok","database":"ok"}`, and a real `POST` (X-API-Key) +
  list + stats + timeline smoke test passed. The orphaned Watchtower container
  from the old stack was removed (`docker rm -f watchtower`) and the smoke row
  deleted, leaving the stack clean.

- 2026-12-18: Session 8 (complete) — added `IMAGE_TAG` support to
  `docker-compose.yml` (`image: erickdev8/mi-app:${IMAGE_TAG:-local}`) and
  `.env.example`; created local `.env` (gitignored) with `IMAGE_TAG=e0374c6c`
  and a generated `API_KEY`; `docker compose pull app` + `docker compose up -d
  --no-build` ran the published multi-arch image (`e0374c6c`, amd64 variant
  digest `sha256:235effa4…`) with PostgreSQL 16, both healthy; `/health` → 200;
  `POST /api/deployments` with `X-API-Key` → 201 (id 2, version `e0374c6c`,
  environment `dev`, `success`, `deployed_by=local-compose-demo`), unauthenticated
  POST → 401; list/detail/stats showed the row and the timeline rendered it;
  evidence saved in `screenshots/stage-09/session-8/` (01–12, including
  `06-timeline-page.png` and `10-openapi-docs.png`); Mentor Questions reference
  answers recorded above.

### How it works / why

- In the student's validated words: "`schema.sql` es como un plano, un
  recetario que guardamos en el repositorio con las instrucciones para poder
  replicar la base de datos en un futuro si es necesario."
- Precision added in session: it replicates **structure + rules + seeds**, not
  data. Live rows will live in the PostgreSQL volume; copies for disaster
  recovery are backups (`pg_dump`), restored and verified by drill. The API
  (Session 2) will be the door; `deployments` is only the table.
- `environments` = the only two valid places (`dev`=1, `prod`=2);
  `deployments` = one history row per deployment, pointing to an environment
  by number instead of free text (no `prd`/`produccionn` drift, stats per
  environment become reliable).

### Commands I used

| Command | Why I used it |
|---|---|
| `git fetch github` / `git fetch gitlab` | Verify both remotes before trusting repo state (parity `git diff` = 0) |
| `git branch -D production` + `git branch production develop` | Correct the branch origin: change branches are always created from `develop` (content was identical to `master`, history/role are not) |
| (file edit) `schema.sql` | Create the Session 1 baseline: two tables, seed, ENUM status, FK, indexes |
| (file edit) `app/main.py` + `app/schemas.py` + `app/templates/index.html` | Session 2 API contract: `GET /health`, list, create (X-API-Key), detail, stats, and the Jinja2 timeline page — stub-verified (deps not installed yet); template render checked with a temporary jinja2 install |
| `pip install -r requirements.txt -r requirements-dev.txt` | Session 4: install the runtime + dev dependencies (pinned versions from the new requirements files) |
| `black --check .` / `flake8 .` / `ruff check .` / `mypy .` | Verify the tool config from `pyproject.toml` / `.flake8` on the repo (all pass) |
| (file edit) `.github/workflows/ci.yml`, `.gitlab-ci.yml` | Corregir instalación de deps tras mover pytest a `requirements-dev.txt` (lint/security desde `requirements-dev.txt`; test instala `requirements.txt -r requirements-dev.txt`; `pip-audit` audita ambos) |
| (file edit) `.github/workflows/ci.yml`, `.gitlab-ci.yml` (job de lint) | El job de lint instala `requirements.txt -r requirements-dev.txt` porque `mypy .` necesita resolver los imports runtime (`fastapi`, `pydantic`, `jinja2`, `psycopg`) |
| (file edit) `docs/environment.md`, `README.md` | Actualizar el árbol de archivos / Repository Layout / First Steps |
| (file edit) `test_app.py` | Session 3 unit tests: pure logic + Pydantic contracts (17 tests) |
| `python -m pytest -q` | Verify all tests: 21 passed (17 new + 4 existing) |
| (file edit) `.github/workflows/ci.yml`, `.gitlab-ci.yml` | Exclude `test_app.py` from Bandit, like `test_principal.py` |
| (file edit) `test_app.py` | Session 3 API tests with `TestClient` (13) + real-DB integration tests (5) |
| (file edit) `.github/workflows/ci.yml`, `.gitlab-ci.yml` | Add `postgres:16` service container, `DATABASE_URL`/`API_KEY` and `schema.sql` init to the `test` job |
| `py -3.11 -m pytest -q -rs` | Verify: 34 passed, 5 skipped locally (DB tests need the CI service container) |
| (file edit) `Dockerfile` | Session 5 v2: digest-pinned base, non-root user, EXPOSE 8000, HEALTHCHECK, uvicorn CMD |
| (file edit) `docker-compose.yml`, `.env.example` | Session 5 stack: app + PostgreSQL, named volume, schema init, internal DB |
| `docker compose config` | Validate the Compose file without the daemon (rendered services/volumes OK) |
| `docker desktop start` / `docker info` | Start Docker Desktop and confirm the daemon is reachable |
| `docker compose up -d` | Build app image, start app + db, apply `schema.sql` on the empty volume |
| `curl localhost:8000/health` | Evidence: 200 `{"status":"ok","database":"ok"}` |
| `docker compose ps` | Evidence: `app` and `db` Up (healthy) |
| `docker rm -f watchtower` | Remove the orphaned container from the old toy stack |
| `git status` | Evidence: `schema.sql` untracked (`??`) on `production`, no commit/push without explicit instruction |

### Problems encountered

| Problem | Investigation | Solution |
|---|---|---|
| Schema defined but never executed; no PostgreSQL exists yet in the project | Stage plan: Compose + init application is Session 5, CI service container is Session 3 | Session 1 checklist keeps "applied locally" unchecked; ADR-0018 documents the intended application. Next execution test: Session 5 |
| Type drift vs ADR-0017: file uses `IDENTITY`/`TIMESTAMP`/`ENUM`, ADR-0017 mentions `BIGSERIAL`/`TIMESTAMPTZ`/`CHECK` | Compared `schema.sql` against ADR-0017 §Consequences (2026-12-16) | Functionally equivalent for the MVP; align consciously before first execution (Session 5) and note the decision in session-log |
| FastAPI/Pydantic/psycopg/jinja2 not installed (deps arrive in Session 4) | Logic was verified with stub modules (fake fastapi/pydantic/psycopg/fastapi.templating); template render checked with a temporary jinja2 install (3.1.6, then removed) | No real execution yet; real run is Session 4 (deps) + Session 5 (PostgreSQL) |
| VS Code incident while opening `schema.sql`: an unrequested `code` launch coincided with a VS Code update and replaced the student's open workspace window | Read-only inspection of VS Code `workspaceStorage` history identified the last saved workspace (`C:\Repo`, 4 editors); a new session was created at 16:29–16:30 during `vscode-updating` | Reopened the `C:\Repo` workspace (4 files restored), then reopened `schema.sql` with `-r` in the **same** session; verified 5 serialized editors. Rule reinforced: never open GUI apps unrequested |
| Job `lint` falló en el step "Ejecutar MyPy" (missing imports) | El job de lint instalaba solo `requirements-dev.txt`; `mypy .` no podía resolver `fastapi`/`pydantic`/`jinja2`/`psycopg` en `app/main.py` | Se corrigió el job de lint en ambos repos para instalar `requirements.txt -r requirements-dev.txt`; verificado en venv limpio (flake8/black/ruff/mypy/pytest/bandit/pip-audit pasan) |

### Lessons learned / self-explanation

> `schema.sql` es el plano/recetario versionado en Git: crea la estructura y
> las reglas una vez en cada volumen vacío. Los datos viven en el volumen de
> PostgreSQL, las copias viven fuera en backups, y solo un restore drill
> probado convierte un backup en recuperación real. Nada de HA/clústeres en
> este MVP: no hay requisito del producto que pague esa complejidad (ADR-0016).

### Evidence

- [x] Schema + explain every column/index (`schema.sql`; explanations in 2026-12-16
      session-log; applied via Compose init on the PostgreSQL volume)
- [x] API contract code: 6 endpoints + timeline page (`app/main.py`, `app/schemas.py`,
      `app/templates/index.html`; verified live via Compose 2026-12-17/18)
- [x] Stack & tooling files (`requirements.txt`, `requirements-dev.txt`, `pyproject.toml`, `.flake8`, `.env.example`) + tool checks (black/flake8/ruff/mypy pass)
- [x] Unit tests green: `test_app.py` (17) + `test_principal.py` (4) = 21 passed
- [x] `/docs` (OpenAPI) screenshot + `curl /health` output — 2026-12-18:
      `screenshots/stage-09/session-8/10-openapi-docs.png`,
      `11-openapi-paths.txt` (6 paths), `02-health.txt` → 200
      `{"status":"ok","database":"ok"}`
- [x] API tests + PostgreSQL service container in CI configured (`test_app.py`;
      34 passed locally, 5 real-DB tests run in CI)
- [x] Coverage gate ≥ 80 % reached (`pytest --cov=app --cov-fail-under=80` →
      93,75 %; 45 passed, 5 skipped)
- [x] Dockerfile v2 + Compose with app + PostgreSQL written; `docker compose
      config` validated (digest pin, non-root, healthcheck, named volume)
- [x] `docker compose up -d` + `curl localhost:8000/health` → 200
      `{"status":"ok","database":"ok"}`; both services `(healthy)`
- [x] Pipeline green evidence: GitHub verified via API in runs #156 (develop),
      #157 (tag `v1.0.1`), #162 (develop), #163 (tag `v1.1.0`) — all jobs green
      (`screenshots/stage-09/session-8/12-github-runs.txt`); GitLab is
      validation-only/private (no live API here; config pushed)
- [x] `docker manifest inspect` output — verified 2026-12-18 for
      `erickdev8/mi-app:e0374c6c` and `:latest` (linux/amd64 + linux/arm64, same
      manifest list; provenance attestations unknown/unknown are normal buildx output)
- [x] Smoke-test log showing `curl /health` → 200
      (`{"status":"ok","database":"ok"}`); 2026-12-18: runs #157 (`v1.0.1`) and
      #163 (`v1.1.0`) `smoke-test` job passed on tags
- [x] Timeline page with a recorded deployment (screenshot/GIF) — 2026-12-18:
      `screenshots/stage-09/session-8/06-timeline-page.png` (deployment `e0374c6c`,
      id 2, `dev`, `success`) + `05-timeline-page.html`
- [x] Deployment loop recorded locally: published image `e0374c6c` pulled and run
      via Compose (`IMAGE_TAG=e0374c6c`), `/health` 200, write via `X-API-Key` → 201,
      timeline updated; outputs `01–04`, `07–12` in the same folder
- [x] Session log + execution plan updated; memory folder synced (2026-12-18)

> ⚠️ **Local state (2026-12-18, end of day):** the Compose stack was run for the
> Session 8 demo (`repo2-app-1` = published `erickdev8/mi-app:e0374c6c`, `amd64`
> variant, and `repo2-db-1` = `postgres:16`, both healthy; deployment id 2 recorded),
> then **stopped** with `docker compose down` — containers and `repo2_default`
> network removed, named volume `repo2_postgres_data` **preserved** with deployment
> id 2. **Docker Desktop stopped** (`docker desktop stop`) to free RAM. The local
> `.env` (gitignored) keeps `IMAGE_TAG=e0374c6c`. Next session: `docker desktop
> start` → `docker info` → `docker compose up -d` → `docker compose ps` →
> `curl localhost:8000/health` → 200.
>
> 🚀 **Next:** Stage 10 — VPS Provisioning with Terraform + cloud-init. **Session 0
> closed, Session 1 complete and Repo2 isolated stack deployed 2026-12-19** (owned
> Hetzner adopted in `infra/`, clean `plan`; Repo2 project `repo2` healthy in `/opt/repo2`
> on `127.0.0.1:8001`; see `docs/stages/stage-10-vps-provisioning.md`). Next: Stage 11
> Session 1 read-only Linux baseline.
