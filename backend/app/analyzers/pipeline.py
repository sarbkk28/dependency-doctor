"""Run every analyzer in order and return the full report dict.
Used by the API's scan service. Pure Python: clients are passed in.

If the vulnerability source is unreachable, the scan still completes with the
graph and conflicts, and the report carries a warning instead of failing."""
import logging

import httpx

from . import vulnerability_scanner
from .conflict_detector import find_cycles
from .graph_builder import resolve
from .metadata_client import MetadataClient
from .parser import parse_manifest
from .recommendation_engine import recommend
from .report import build_report
from .vulnerability_scanner import OSVClient

log = logging.getLogger(__name__)


class _NoAdvisories:
    """Stand-in when OSV is down: reports nothing, so nothing is claimed safe or unsafe."""
    def query_batch(self, pairs):
        return [[] for _ in pairs]

    def get_vuln(self, vuln_id):
        raise KeyError(vuln_id)


def analyze(filename: str, text: str, meta: MetadataClient, osv: OSVClient) -> dict:
    parsed = parse_manifest(filename, text)
    graph = resolve(parsed.deps, meta)
    cycles = find_cycles(graph.edges)
    pairs = [(n.name, n.version) for n in graph.nodes.values()]

    warnings: list[str] = []
    try:
        vulns = vulnerability_scanner.scan(pairs, osv)
    except httpx.HTTPError as exc:
        log.warning("OSV unavailable: %s", exc)
        warnings.append(f"Vulnerability check skipped: OSV unreachable ({type(exc).__name__}). "
                        "Recommendations below are NOT checked against advisories.")
        vulns, osv = [], _NoAdvisories()

    recs = recommend(graph, {v.package for v in vulns}, meta, osv)
    report = build_report(filename, parsed, graph, cycles, vulns, recs)
    report["warnings"] = warnings
    return report
