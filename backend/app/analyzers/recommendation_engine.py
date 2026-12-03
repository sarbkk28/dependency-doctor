"""Module D: upgrade recommendations.

Key rule from the plan: "newer" is not the same as "compatible".

For each package we look at the constraints OTHER packages put on it (the
user's own pin is the thing we're proposing to change, so it is ignored).
The suggestion is the highest version that
  1. satisfies every constraint from the other packages in the graph, and
  2. has no known advisory in OSV.

"verified" here means verified against the declared constraints of this graph,
not "tested at runtime". A new version may also bring new dependencies of its
own, which we do not re-resolve. The reason text says so.
"""
from packaging.specifiers import SpecifierSet
from packaging.version import Version

from .entities import ROOT, GraphResult, Recommendation
from .metadata_client import MetadataClient
from .vulnerability_scanner import OSVClient, vulnerable_set

CANDIDATES_TO_CHECK = 5   # how many top versions per package we ask OSV about


def recommend(
    graph: GraphResult,
    vulnerable_now: set[str],          # package names with a current advisory
    metadata: MetadataClient,
    osv: OSVClient,
) -> list[Recommendation]:
    # 1. Collect constraints from non-ROOT parents, per package.
    others: dict[str, list[tuple[str, str]]] = {}
    for e in graph.edges:
        if e.parent != ROOT:
            others.setdefault(e.child, []).append((e.parent, e.specifier))

    # 2. Candidate versions per package, newest first.
    plans: dict[str, dict] = {}
    to_check: list[tuple[str, str]] = []
    for name, node in graph.nodes.items():
        current = Version(node.version)
        available = sorted(metadata.versions(name), reverse=True)
        latest = available[0] if available else current
        spec = SpecifierSet()
        for _, s in others.get(name, []):
            spec &= SpecifierSet(s)
        allowed = [v for v in available if v >= current and spec.contains(v, prereleases=True)]
        top = allowed[:CANDIDATES_TO_CHECK]
        plans[name] = {"current": current, "latest": latest, "allowed": top, "spec": spec}
        to_check += [(name, str(v)) for v in top]

    # 3. One OSV round-trip for all candidates.
    bad = vulnerable_set(to_check, osv)

    # 4. Decide per package.
    conflicted = {c.package: c for c in graph.conflicts}
    recs: list[Recommendation] = []
    for name, p in sorted(plans.items()):
        current, latest = p["current"], p["latest"]
        safe = next((v for v in p["allowed"] if (name, str(v)) not in bad), None)
        blockers = [f"{parent} ({s})" for parent, s in others.get(name, [])
                    if not SpecifierSet(s).contains(latest, prereleases=True)]
        is_vuln = name in vulnerable_now
        direct = graph.nodes[name].direct

        if name in conflicted:
            # No single version satisfies everyone, so an upgrade suggestion would
            # be meaningless. Point at the packages that need to change instead.
            parents = sorted({"your project" if d.parent == ROOT else d.parent
                              for d in conflicted[name].demands})
            status = "conflict"
            why = [f"version conflict between {', '.join(parents)}; resolve it by "
                   f"upgrading or relaxing one of those first"]
            if is_vuln:
                why.append(f"{current} also has known advisories")
            safe = None
        elif safe is not None and safe > current:
            status = "upgrade"
            why = [f"{safe} is the newest version allowed by every other package in the graph"]
            if is_vuln:
                why.insert(0, f"{current} has known advisories; {safe} has none in OSV")
            if safe < latest:
                why.append(f"latest {latest} is blocked by: {', '.join(blockers) or 'known advisories'}")
            if not direct:
                why.append("transitive: add a constraint or upgrade its parent")
            why.append("verified against declared constraints only, not runtime-tested")
        elif is_vuln:
            status = "vulnerable_no_safe_version"
            why = [f"{current} has known advisories and no newer allowed version is advisory-free"]
            if blockers:
                why.append(f"held back by: {', '.join(blockers)}")
            safe = None
        elif current < latest:
            status = "blocked"
            why = [f"newer {latest} exists but is blocked by: {', '.join(blockers) or 'known advisories'}"]
            safe = None
        else:
            status = "up_to_date"
            why = ["already on the latest stable release"]
            safe = None

        recs.append(Recommendation(
            package=name,
            current=str(current),
            latest=str(latest),
            suggested=str(safe) if safe else None,
            status=status,
            direct=direct,
            reason="; ".join(why),
        ))
    return recs
