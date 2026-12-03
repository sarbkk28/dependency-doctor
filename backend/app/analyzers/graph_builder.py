"""Module B (part 1): build the resolved dependency graph.

Algorithm: BFS from the user's direct dependencies.

  For every package we keep a list of *demands*: (who asked, what range).
  The version we pick must satisfy ALL demands, so we intersect them.

  - First time we see a package: pick the highest version in the intersection,
    then read that version's requires_dist and enqueue its children.
  - Seen before, and the chosen version still fits the new demand: fine.
  - Seen before, chosen version no longer fits, but ANOTHER version would:
    we picked too early. Remember the extra constraint and restart the BFS
    ("learned constraints"). Bounded by MAX_RESTARTS.
  - No published version fits all demands: CONFLICT.

This is a greedy resolver, not pip's full backtracking resolver: it never tries
an older version of a *parent* to make a conflict go away. So conflicts are
reported as "under latest-compatible selection". See docs/decisions.md D-003.
"""
from collections import deque

from packaging.markers import Marker, default_environment
from packaging.requirements import InvalidRequirement, Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name
from packaging.version import Version

from .metadata_client import MetadataClient, PackageNotFound
from .entities import ROOT, Conflict, DeclaredDep, Demand, Edge, GraphResult, Node

MAX_RESTARTS = 20

# The environment we evaluate markers against: CPython 3.12 on Linux x86_64.
TARGET_ENV: dict[str, str] = {
    **default_environment(),
    "python_version": "3.12",
    "python_full_version": "3.12.0",
    "implementation_name": "cpython",
    "platform_python_implementation": "CPython",
    "sys_platform": "linux",
    "platform_system": "Linux",
    "os_name": "posix",
    "platform_machine": "x86_64",
}


class _Restart(Exception):
    def __init__(self, name: str, spec: SpecifierSet):
        self.name, self.spec = name, spec


def _applies(req: Requirement, env: dict, extras: set[str]) -> bool:
    """Does this requirement apply on the target env with these extras?"""
    if req.marker is None:
        return True
    # Evaluate once with no extra (base deps) and once per requested extra.
    return any(req.marker.evaluate({**env, "extra": e}) for e in ("", *extras))


def _combined(demands: list[tuple[str, str | None, SpecifierSet]]) -> SpecifierSet:
    spec = SpecifierSet()
    for _, _, s in demands:
        spec &= s
    return spec


def resolve(
    declared: list[DeclaredDep],
    client: MetadataClient,
    env: dict | None = None,
    max_depth: int = 10,
    max_nodes: int = 500,
) -> GraphResult:
    env = env or TARGET_ENV
    learned: dict[str, SpecifierSet] = {}
    for attempt in range(MAX_RESTARTS + 1):
        try:
            result = _bfs(declared, client, env, learned, max_depth, max_nodes)
            result.restarts = attempt
            return result
        except _Restart as r:
            learned[r.name] = learned.get(r.name, SpecifierSet()) & r.spec
    # Gave up restarting: run once more and report whatever conflicts remain.
    result = _bfs(declared, client, env, learned, max_depth, max_nodes, allow_restart=False)
    result.restarts = MAX_RESTARTS
    return result


def _bfs(declared, client, env, learned, max_depth, max_nodes, allow_restart=True) -> GraphResult:
    result = GraphResult()
    chosen: dict[str, Version] = {}
    demands: dict[str, list[tuple[str, str | None, SpecifierSet]]] = {}
    expanded_extras: dict[str, set[str]] = {}
    conflicted: set[str] = set()
    edges: set[Edge] = set()

    # queue item: (parent, parent_version, child, specifier, extras, depth)
    queue: deque = deque()
    for d in declared:
        if d.marker and not Marker(d.marker).evaluate({**env, "extra": ""}):
            continue  # e.g. a Windows-only line; not part of a Linux install
        queue.append((ROOT, None, d.name, SpecifierSet(d.specifier), set(d.extras), 1))

    while queue:
        parent, parent_ver, name, spec, extras, depth = queue.popleft()

        if depth > max_depth:
            result.truncated = True
            continue
        if name in result.not_found:
            continue

        demands.setdefault(name, []).append((parent, parent_ver, spec))
        edges.add(Edge(parent, name, str(spec)))
        combined = _combined(demands[name])

        # ----- already chosen a version for this package -----
        if name in chosen:
            node = result.nodes[name]
            node.depth = min(node.depth, depth)
            node.direct = node.direct or parent == ROOT
            if not combined.contains(chosen[name], prereleases=True):
                if allow_restart and name not in conflicted:
                    fits = list(combined.filter(client.versions(name)))
                    if fits:
                        raise _Restart(name, combined)
                conflicted.add(name)
                continue
            new_extras = extras - expanded_extras[name]
            if new_extras:
                _expand(name, chosen[name], new_extras, depth, client, env, result, queue)
                expanded_extras[name] |= new_extras
            continue

        # ----- first time: choose a version -----
        # Every lookup costs network calls, including ones that 404, so all count.
        if len(result.nodes) + len(result.not_found) >= max_nodes:
            result.truncated = True
            continue
        try:
            available = client.versions(name)
        except PackageNotFound:
            result.not_found.append(name)
            continue

        candidates = list((combined & learned.get(name, SpecifierSet())).filter(available))
        if not candidates:  # learned constraint may be stale; fall back
            candidates = list(combined.filter(available))
        if not candidates:
            conflicted.add(name)
            continue

        version = max(candidates)
        chosen[name] = version
        result.nodes[name] = Node(name, str(version), direct=parent == ROOT, depth=depth)
        expanded_extras[name] = set(extras)
        _expand(name, version, extras, depth, client, env, result, queue)

    result.edges = sorted(edges, key=lambda e: (e.parent, e.child))
    result.conflicts = [_explain(n, demands[n], chosen.get(n)) for n in sorted(conflicted)]
    return result


def _expand(name, version, extras, depth, client, env, result, queue) -> None:
    """Enqueue the dependencies of name==version that apply to env + extras."""
    reqs = client.requires(name, version)
    if reqs is None:
        result.missing_metadata.append(f"{name}=={version}")
        return
    for raw in reqs:
        try:
            req = Requirement(raw)
        except InvalidRequirement:
            continue
        if not _applies(req, env, extras):
            continue
        child = canonicalize_name(req.name)
        queue.append((name, str(version), child, req.specifier, set(req.extras), depth + 1))


def _explain(name, demands, chosen) -> Conflict:
    ds = [Demand(p, pv, str(s) or "(any)") for p, pv, s in demands]
    who = "; ".join(
        f"{'your project' if d.parent == ROOT else f'{d.parent} {d.parent_version}'} wants {d.specifier}"
        for d in ds
    )
    return Conflict(package=name, demands=ds, message=f"No version of {name} satisfies: {who}")
