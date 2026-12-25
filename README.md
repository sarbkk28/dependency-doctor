# DependencyDoctor

[![CI](https://github.com/sarbkk28/dependency-doctor/actions/workflows/ci.yml/badge.svg)](https://github.com/sarbkk28/dependency-doctor/actions/workflows/ci.yml)

> Know what's inside your Python project. Find what's outdated, incompatible and vulnerable.

Upload a `requirements.txt` or `pyproject.toml` and DependencyDoctor resolves the full dependency tree from PyPI metadata, finds version conflicts and names the packages that cause them, checks every resolved version against OSV security advisories, and suggests upgrades that are checked against the rest of the graph instead of just "latest".

**Live demo:** https://dependency-doctor.onrender.com

![Conflicts and summary](docs/conflicts.png)

![Dependency graph](docs/graph.png)

## What it finds

Run against [`sample_projects/conflicting/requirements.txt`](sample_projects/conflicting/requirements.txt):

| | Result |
|---|---|
| Packages | 18 resolved (6 declared, 13 transitive) |
| Conflicts | `urllib3` (you want `>=2.0`, requests 2.19 wants `<1.24`), `numpy` (you pin `<1.22`, pandas 2.2 needs `>=1.26`), `idna` (requests wants `<2.8`, anyio wants `>=2.8`; this one is two levels deep and not in the file at all) |
| Vulnerabilities | 15 OSV advisories across requests, starlette, idna and numpy, each with severity and fixed version |
| Upgrades | e.g. `numpy 1.21.6 → 1.26.4`: newest version allowed by pandas and free of advisories (latest 2.x is blocked by pandas `<2`) |

## How it works

```
React UI ──► FastAPI routes ──► scan service (background task, status: pending → running → completed | failed)
                                    │
                                    ▼
                               analyzers/  (pure Python, no web or DB imports)
                                 parser            PEP 508 lines → DeclaredDep
                                 graph_builder     BFS over PyPI requires_dist, markers, extras
                                 conflict_detector cycle detection (3-colour DFS)
                                 vulnerability_scanner  OSV batch query, alias de-duplication
                                 recommendation_engine  highest version allowed by the graph and advisory-free
                                    │
                                    ▼
                               PostgreSQL  (projects, scans, dependencies, findings)
```

### Engineering decisions

Full reasoning in [docs/decisions.md](docs/decisions.md).

- **Never installs anything.** Dependency edges come from PyPI's JSON API (`requires_dist`), not `pip install`. This is also why it queries OSV directly rather than running `pip-audit`, which creates a virtualenv and installs packages.
- **Greedy resolver with learned constraints.** BFS picks the highest version satisfying every demand seen so far. If a later demand rules that pick out but another version would satisfy everyone, it records the constraint and restarts. Real conflicts are reported with every (parent, specifier) pair. It is not pip's full backtracking resolver, so the report says "conflict under latest-compatible selection".
- **"Newer" ≠ "compatible".** Recommendations only use versions that satisfy the constraints of every other package in the graph, skip versions with advisories, and say they are verified against declared constraints, not runtime-tested.
- **Degrades instead of failing.** If OSV is unreachable the scan still completes with graph and conflicts, and the report carries a warning.
- **Bounded work.** Upload size limit, ≤200 declared dependencies, ≤500 package lookups, depth ≤10, HTTP timeouts.
- **Testable by design.** PyPI and OSV sit behind small interfaces; the 38 tests use in-memory fakes and run with no network.

## Running it

### Quick start (GitHub Codespaces or any Linux/Mac)

```bash
cp .env.example backend/.env     # optional: use Postgres via Docker instead of SQLite
./dev.sh                         # installs, starts DB + backend + frontend
```
Open http://localhost:5173 and click **Try a sample**.

### Full stack in Docker

```bash
docker compose --profile full up --build     # http://localhost:8000
```

### CLI

```bash
cd backend
pip install -r requirements.txt
python -m app.cli scan ../sample_projects/conflicting/requirements.txt --json report.json
```

### Tests

```bash
cd backend && pytest -q          # 38 tests
```

### Deploy (Render, free tier)

Render dashboard → **New → Blueprint** → select this repo. [`render.yaml`](render.yaml) creates the web service (from the `Dockerfile`) and a Postgres database.

## API

Interactive docs at `/docs`.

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

## Tech stack

Python 3.12 · FastAPI · SQLAlchemy 2.0 · Alembic · PostgreSQL · Pydantic v2 · `packaging` · httpx · OSV API · React + TypeScript · Tailwind CSS · React Flow + dagre · Pytest · Docker · GitHub Actions

## Known limitations / next steps

- Network calls are sequential; parallelising PyPI and OSV lookups would cut scan time from ~15 s to a few seconds.
- No backtracking: a conflict might be avoidable with an older version of a parent package.
- Suggested upgrades are not re-resolved, so a new version's own new dependencies aren't checked.
- No user accounts yet; all projects are visible to anyone using the instance.
