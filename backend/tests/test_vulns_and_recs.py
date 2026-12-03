from app.analyzers.graph_builder import resolve
from app.analyzers.parser import parse_requirements_txt
from app.analyzers.recommendation_engine import recommend
from app.analyzers.vulnerability_scanner import scan
from tests.fakes import FakeMetadataClient, FakeOSVClient

GHSA = {
    "id": "GHSA-aaaa",
    "aliases": ["CVE-2024-0001", "PYSEC-1"],
    "summary": "Header leak",
    "database_specific": {"severity": "MODERATE"},
    "affected": [{
        "package": {"ecosystem": "PyPI", "name": "Requests"},
        "ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": "2.20.0"}]}],
    }],
}
PYSEC = {  # same issue, different database, no severity
    "id": "PYSEC-1",
    "aliases": ["CVE-2024-0001", "GHSA-aaaa"],
    "summary": "Header leak",
    "affected": GHSA["affected"],
}


def test_scan_extracts_fields_and_dedupes_aliases():
    osv = FakeOSVClient({("requests", "2.19.0"): ["PYSEC-1", "GHSA-aaaa"]},
                        {"GHSA-aaaa": GHSA, "PYSEC-1": PYSEC})
    vulns = scan([("requests", "2.19.0"), ("idna", "3.0")], osv)
    assert len(vulns) == 1
    v = vulns[0]
    assert v.severity == "MODERATE"            # taken from the GHSA twin
    assert v.fixed_versions == ["2.20.0"]
    assert v.affected_ranges == [">=0, <2.20.0"]
    assert "CVE-2024-0001" in v.aliases
    assert v.source == "OSV" and v.fetched_at


def _graph(manifest, index):
    meta = FakeMetadataClient(index)
    return resolve(parse_requirements_txt(manifest).deps, meta), meta


def test_suggests_highest_safe_version_and_skips_vulnerable_latest():
    g, meta = _graph("a==1.0\n", {"a": {"1.0": [], "2.0": [], "3.0": []}})
    osv = FakeOSVClient({("a", "1.0"): ["X"], ("a", "3.0"): ["Y"]})
    rec = recommend(g, {"a"}, meta, osv)[0]
    assert rec.status == "upgrade" and rec.suggested == "2.0"
    assert "known advisories" in rec.reason


def test_newer_version_blocked_by_parent_is_not_recommended():
    idx = {"app": {"1.0": ["lib<2"]}, "lib": {"1.0": [], "2.0": []}}
    g, meta = _graph("app\n", idx)
    rec = next(r for r in recommend(g, set(), meta, FakeOSVClient({})) if r.package == "lib")
    assert rec.status == "blocked" and rec.suggested is None
    assert "app" in rec.reason


def test_vulnerable_with_no_safe_option():
    idx = {"app": {"1.0": ["lib<2"]}, "lib": {"1.0": [], "2.0": []}}
    g, meta = _graph("app\n", idx)
    osv = FakeOSVClient({("lib", "1.0"): ["X"]})
    rec = next(r for r in recommend(g, {"lib"}, meta, osv) if r.package == "lib")
    assert rec.status == "vulnerable_no_safe_version"


def test_up_to_date():
    g, meta = _graph("a\n", {"a": {"1.0": [], "2.0": []}})
    assert recommend(g, set(), meta, FakeOSVClient({}))[0].status == "up_to_date"


def test_conflicted_package_gets_conflict_status_not_upgrade():
    idx = {"a": {"1.0": ["x>=2"]}, "b": {"1.0": ["x<2"]}, "x": {"1.0": [], "2.0": []}}
    g, meta = _graph("a\nb\n", idx)
    rec = next(r for r in recommend(g, {"x"}, meta, FakeOSVClient({})) if r.package == "x")
    assert rec.status == "conflict" and rec.suggested is None
    assert "a" in rec.reason and "b" in rec.reason
