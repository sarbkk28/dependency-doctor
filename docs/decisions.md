# Engineering decisions

Short records of choices you'll want to explain in an interview. Add one whenever you pick between two reasonable options.

## D-001 Modular monolith, not microservices
One FastAPI app. Analyzers are pure Python modules with no web/DB imports, so the "service boundary" lives at the module level and can be split later if ever needed.

## D-002 Transitive metadata comes from the PyPI JSON API, not from installing
`GET https://pypi.org/pypi/<name>/<version>/json` returns `info.requires_dist`, which is enough to build edges without executing anything.
Known gap: some old sdist-only releases publish no `requires_dist`. Those nodes are marked `metadata_unavailable` rather than guessed.

## D-003 Greedy resolution, not full backtracking
Picking one version per package so that all constraints hold is a search problem (pip uses a backtracking resolver, `resolvelib`). For the MVP:
1. For each direct dependency, pick the highest version satisfying its declared specifier.
2. BFS through `requires_dist`, intersecting specifiers per package; pick the highest version matching the intersection.
3. If the intersection is empty, record a conflict with every contributing (parent, specifier) pair.

4. If a package was already picked and a later demand rules that version out but another version fits everyone, the pick was premature: remember the combined constraint and restart the BFS ("learned constraints", max 20 restarts). Test: `test_compatible_diamond_restarts_instead_of_false_conflict`.

Consequence: a conflict reported here *may* be avoidable by choosing an older parent version. The report says "conflict under latest-compatible selection", not "unsatisfiable". Backtracking is a stretch goal.

## D-004 OSV directly instead of pip-audit
`pip-audit -r requirements.txt` resolves unpinned requirements by creating a virtualenv and running pip, which installs packages, against NFR-1. Since we already resolve versions ourselves (D-003), we query OSV's `/v1/querybatch` with exact `(name, version)` pairs. That's the same advisory data pip-audit uses, without installing anything. pip-audit can still be mentioned as a CLI cross-check.

## D-005 `packaging` for versions; graph logic hand-written
`packaging.requirements.Requirement`, `SpecifierSet`, `Version` and `markers` handle PEP 440/508 correctly. Traversal, cycle detection and conflict attribution are implemented by hand. NetworkX is used only in tests as an oracle.

## D-006 Scans run as FastAPI BackgroundTasks
`POST /scans/{id}/start` returns `202 Accepted`; the client polls `GET /scans/{id}`. Good enough for the MVP, with no Celery/Redis. Trade-off: in-flight scans are lost on restart, so startup marks stale `running` scans as `failed`.
