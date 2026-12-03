"""Bundle every analyzer's output into one JSON-serialisable report.
The CLI writes this to disk; the API (Step 4) will return the same dict."""
from dataclasses import asdict
from datetime import datetime, timezone

from .entities import GraphResult, ParseResult, Recommendation, Vulnerability


def build_report(
    filename: str,
    parsed: ParseResult,
    graph: GraphResult,
    cycles: list[list[str]],
    vulns: list[Vulnerability],
    recs: list[Recommendation],
) -> dict:
    return {
        "tool": "DependencyDoctor",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "manifest": filename,
        "target_environment": "CPython 3.12, Linux x86_64",
        "summary": {
            "declared": len(parsed.deps),
            "resolved_packages": len(graph.nodes),
            "transitive": sum(not n.direct for n in graph.nodes.values()),
            "parse_errors": len(parsed.errors),
            "conflicts": len(graph.conflicts),
            "cycles": len(cycles),
            "vulnerabilities": len(vulns),
            "upgrades_suggested": sum(r.status == "upgrade" for r in recs),
        },
        "parse": asdict(parsed),
        "graph": {
            "nodes": [asdict(n) for n in graph.nodes.values()],
            "edges": [asdict(e) for e in graph.edges],
            "not_found": graph.not_found,
            "missing_metadata": graph.missing_metadata,
            "truncated": graph.truncated,
        },
        "conflicts": [asdict(c) for c in graph.conflicts],
        "cycles": cycles,
        "vulnerabilities": [asdict(v) for v in vulns],
        "recommendations": [asdict(r) for r in recs],
        "notes": [
            "Resolution is greedy (latest compatible); conflicts are reported under that selection.",
            "Suggested versions are checked against declared constraints and OSV, not runtime-tested.",
        ],
    }
