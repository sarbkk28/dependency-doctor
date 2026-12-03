# Requirements

## Problem statement

Python projects depend on third-party packages that drift out of date, conflict with each other through transitive requirements, or carry known vulnerabilities. Transitive problems are especially hard to spot by reading a `requirements.txt`, because that file lists constraints, not the resolved tree. DependencyDoctor turns a manifest into a graph-backed, explainable health report.

## Functional requirements

### FR-1 Projects & auth
- FR-1.1 A user can register and log in (JWT).
- FR-1.2 A user can create projects and only access their own projects and scans.

### FR-2 Upload & parse (Module A)
- FR-2.1 Accept `requirements.txt` and `pyproject.toml` (PEP 621 `[project.dependencies]` and `[project.optional-dependencies]`). `Pipfile.lock` is a stretch goal.
- FR-2.2 Extract package name (PEP 503-normalised), version specifier, extras and environment markers per line.
- FR-2.3 Report malformed lines with line numbers without failing the whole file.
- FR-2.4 Flag duplicate declarations and declarations whose specifiers cannot both hold (e.g. `x>=2` and `x<1`).
- FR-2.5 Report but do not follow `-r`, `-e`, `--index-url`, VCS and URL requirements.

### FR-3 Graph & conflicts (Module B)
- FR-3.1 Fetch dependency metadata (`requires_dist`) from PyPI for a chosen version of each package, without installing anything.
- FR-3.2 Build an adjacency-list graph; mark each node direct or transitive.
- FR-3.3 Evaluate environment markers against a target environment (default: Python 3.12, Linux).
- FR-3.4 Detect cycles.
- FR-3.5 For every package, intersect all incoming specifiers; if the intersection matches no published version, report a conflict listing each requiring package and its specifier.
- FR-3.6 Return graph data (nodes, edges, depth) for visualisation.

### FR-4 Vulnerabilities (Module C)
- FR-4.1 Query OSV for each resolved `(package, version)`.
- FR-4.2 Report advisory ID, aliases (CVE/GHSA), severity when present, affected ranges, fixed versions, source and fetch timestamp.

### FR-5 Recommendations (Module D)
- FR-5.1 Flag packages whose resolved version is behind the latest release.
- FR-5.2 Suggest the highest version that satisfies every incoming constraint and has no known advisory; label it `verified-against-graph` or `newer-unverified`.
- FR-5.3 Each suggestion carries a human-readable reason.

### FR-6 Scans & reports
- FR-6.1 Scans have status `pending → running → completed | failed`, with an error message on failure.
- FR-6.2 Results persist in PostgreSQL and can be downloaded as JSON.

## Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-1 Security | Uploads are data only: never executed, never installed. Max upload 256 KB, UTF-8 text only. |
| NFR-2 Robustness | Every external call has a timeout (≤10 s) and retry with backoff; one bad package fails that node, not the scan. |
| NFR-3 Performance | A 50-direct-dependency manifest completes in < 60 s with a warm metadata cache. |
| NFR-4 Bounded work | Graph depth and node count are capped (e.g. depth 10, 500 nodes) and the report says when a cap was hit. |
| NFR-5 Honesty | The report distinguishes declared vs resolved, and verified vs unverified compatibility. |
| NFR-6 Secrets | No secrets in logs or reports; config via environment variables. |
| NFR-7 Testability | Analyzer modules have no network or DB dependency in unit tests (metadata client is injected and faked). |
| NFR-8 Quality | ≥ 80% coverage on `analyzers/`; CI runs lint + tests on every push. |

## Out of scope (MVP)

Microservices, queues, Kubernetes, full backtracking resolution (see decisions.md), private package indexes, non-Python ecosystems.
