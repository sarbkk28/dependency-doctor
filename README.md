# DependencyDoctor

> Know what's inside your Python project. Find what's outdated, incompatible and vulnerable.

DependencyDoctor analyses Python dependency manifests (`requirements.txt`, `pyproject.toml`) and produces an actionable health report: the resolved dependency graph, version conflicts with the packages that cause them, known vulnerabilities, and upgrade suggestions that say whether a version is *verified compatible* or just *newer*.

## Status

✅ Analysis engine, REST API and web UI working. 🚧 Next: Docker, CI, deploy. See [docs/requirements.md](docs/requirements.md) and [docs/decisions.md](docs/decisions.md).

## Features (planned)

| Module | What it does |
|---|---|
| A. Scanner | Parses manifests, validates entries, extracts names, specifiers, markers, duplicates |
| B. Graph & conflicts | Builds direct + transitive graph from PyPI metadata; detects cycles and unsatisfiable constraints; names the packages responsible |
| C. Vulnerabilities | Queries OSV for advisories on resolved versions; shows IDs, severity, affected ranges, fix versions, source and timestamp |
| D. Upgrades | Suggests upgrades that satisfy every constraint in the graph and avoid known-vulnerable versions; explains each suggestion |

## Architecture

A modular monolith: one FastAPI app, clearly separated layers.

```
React UI ──► FastAPI (api/routes)
                 │
                 ▼
            services/  ── orchestrates a scan, owns scan status
                 │
                 ▼
            analyzers/ ── parser → graph_builder → conflict_detector
                 │                    │
                 │                    └─► metadata client (PyPI JSON API, cached, time-limited)
                 ├─► vulnerability_scanner (OSV API)
                 └─► recommendation_engine
                 │
                 ▼
            repositories/ ──► PostgreSQL (users, projects, scans, dependencies, findings)
```

`analyzers/` is pure Python with no FastAPI or DB imports, so it can be unit-tested in isolation.

## Safety model

Uploaded files are treated strictly as data. Scans never run `setup.py`, never `pip install` anything, and only read published metadata over HTTPS with size and time limits.

## Tech stack

Python 3.12 · FastAPI · PostgreSQL · SQLAlchemy 2.0 · Alembic · Pydantic v2 · `packaging` · OSV API · React + Tailwind · Pytest · Docker Compose · GitHub Actions

## Repository layout

```
backend/
  app/
    api/routes/      HTTP endpoints
    core/            config, security, logging
    models/          SQLAlchemy models
    schemas/         Pydantic schemas
    repositories/    DB access
    services/        scan orchestration
    analyzers/       parser, graph, conflicts, vulns, recommendations
    database/        engine + session
  tests/
  alembic/
frontend/
sample_projects/     manifests with intentional conflicts / vulns
docs/
```

## Getting started

```bash
cd backend
pip install -r requirements.txt
pytest -q                                            # 35 tests, no network needed
```

### CLI

```bash
python -m app.cli scan ../sample_projects/conflicting/requirements.txt --json report.json
```

### API

```bash
docker compose up -d db                      # from repo root: Postgres 16
cp ../.env.example .env                      # points the app at Postgres
alembic upgrade head                         # create tables
uvicorn app.main:app --reload                # http://localhost:8000/docs
```

Without Docker, skip the first two lines: the app falls back to a local SQLite file.

### Web UI

```bash
cd frontend
npm install
npm run dev                                  # http://localhost:5173
```

Click **Try a sample** to scan a manifest with deliberate conflicts and vulnerabilities.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/projects` | Create a project |
| GET | `/api/v1/projects/{id}/scans` | Scan history |
| POST | `/api/v1/projects/{id}/upload` | Upload a manifest → pending scan |
| POST | `/api/v1/scans/{id}/start` | Start scan (202, runs in background) |
| GET | `/api/v1/scans/{id}` | Status + summary |
| GET | `/api/v1/scans/{id}/dependencies` | Resolved packages (paginated) |
| GET | `/api/v1/scans/{id}/graph` | Nodes + edges |
| GET | `/api/v1/scans/{id}/conflicts` | Conflicts + cycles |
| GET | `/api/v1/scans/{id}/vulnerabilities` | OSV advisories |
| GET | `/api/v1/scans/{id}/recommendations` | Upgrade suggestions |
| GET | `/api/v1/scans/{id}/report` | Download full JSON report |
