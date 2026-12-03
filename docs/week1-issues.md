# Week 1 GitHub issues

Copy each into a GitHub issue (label: `week-1`).

1. **Scaffold repo & docs** — README, requirements, decisions log, folder layout. _(Day 1)_
2. **FastAPI + Postgres local setup** — venv, `app/main.py` with `/health`, Postgres via docker, `pydantic-settings` config from `.env`. _(Day 2)_
3. **SQLAlchemy 2.0 models** — users, projects, scans, dependencies, findings with relationships and FKs; session dependency. _(Day 3)_
4. **Alembic + project APIs** — initial migration; `POST /projects`, `GET /projects/{id}`. _(Day 4)_
5. **requirements.txt parser** — `packaging.Requirement` per line; skip comments/blank/options; line-numbered errors; PEP 503 name normalisation; duplicate detection. _(Day 5)_
6. **pyproject.toml parser** — `tomllib`; PEP 621 deps + optional deps; markers preserved; same output schema as #5. _(Day 6)_
7. **Parser test suite** — valid, malformed, duplicates, markers, extras, `-r`/`-e`/URL lines, empty file, non-UTF-8, oversize upload. _(Day 7)_

**Milestone:** upload a manifest via the API and get back structured dependencies.
