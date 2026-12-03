from app.analyzers.conflict_detector import find_cycles
from app.analyzers.entities import ROOT
from app.analyzers.graph_builder import resolve
from app.analyzers.parser import parse_requirements_txt
from tests.fakes import FakeMetadataClient


def run(manifest: str, index: dict, **kw):
    return resolve(parse_requirements_txt(manifest).deps, FakeMetadataClient(index), **kw)


def test_transitive_chain_and_depth():
    idx = {"a": {"1.0": ["b>=1"]}, "b": {"1.0": ["c"]}, "c": {"1.0": []}}
    g = run("a\n", idx)
    assert {n: (g.nodes[n].depth, g.nodes[n].direct) for n in g.nodes} == {
        "a": (1, True), "b": (2, False), "c": (3, False)}
    assert not g.conflicts


def test_picks_highest_matching_version():
    idx = {"a": {"1.0": [], "2.0": [], "3.0": []}}
    assert run("a<3\n", idx).nodes["a"].version == "2.0"


def test_compatible_diamond_restarts_instead_of_false_conflict():
    # a wants x>=1 (greedy picks 3.0), then b wants x<3 -> must re-pick 2.0
    idx = {
        "a": {"1.0": ["x>=1"]},
        "b": {"1.0": ["x<3"]},
        "x": {"1.0": [], "2.0": [], "3.0": []},
    }
    g = run("a\nb\n", idx)
    assert g.nodes["x"].version == "2.0"
    assert not g.conflicts
    assert g.restarts == 1


def test_real_conflict_names_both_culprits():
    idx = {
        "a": {"1.0": ["x>=2"]},
        "b": {"1.0": ["x<2"]},
        "x": {"1.0": [], "2.0": []},
    }
    g = run("a\nb\n", idx)
    assert [c.package for c in g.conflicts] == ["x"]
    parents = {d.parent for d in g.conflicts[0].demands}
    assert parents == {"a", "b"}


def test_user_pin_conflicts_with_transitive():
    # Same shape as requests 2.19 needing urllib3<1.24 while the user pins urllib3>=2
    idx = {
        "requests": {"2.19.0": ["urllib3<1.24,>=1.21.1"]},
        "urllib3": {"1.23": [], "2.2.0": []},
    }
    g = run("requests==2.19.0\nurllib3>=2.0\n", idx)
    assert g.conflicts[0].package == "urllib3"
    assert {d.parent for d in g.conflicts[0].demands} == {ROOT, "requests"}


def test_conflicting_duplicate_declarations():
    idx = {"a": {"1.0": [], "2.0": []}}
    g = run("a==1.0\na==2.0\n", idx)
    assert g.conflicts and g.conflicts[0].package == "a"


def test_platform_marker_skipped():
    idx = {"a": {"1.0": ['winlib; sys_platform == "win32"', "b"]}, "b": {"1.0": []}}
    g = run("a\n", idx)
    assert "winlib" not in g.nodes and "b" in g.nodes


def test_extras_only_pulled_when_requested():
    idx = {"a": {"1.0": ['fast; extra == "speed"']}, "fast": {"1.0": []}}
    assert "fast" not in run("a\n", idx).nodes
    assert "fast" in run("a[speed]\n", idx).nodes


def test_cycle_detected():
    idx = {"a": {"1.0": ["b"]}, "b": {"1.0": ["a"]}}
    g = run("a\n", idx)
    assert find_cycles(g.edges) == [["a", "b", "a"]]


def test_unknown_package_and_missing_metadata():
    idx = {"a": {"1.0": None}}
    g = run("a\nghost\n", idx)
    assert g.not_found == ["ghost"]
    assert g.missing_metadata == ["a==1.0"]


def test_depth_cap():
    idx = {"a": {"1.0": ["b"]}, "b": {"1.0": ["c"]}, "c": {"1.0": []}}
    g = run("a\n", idx, max_depth=2)
    assert "c" not in g.nodes and g.truncated


def test_unknown_packages_count_toward_lookup_budget():
    manifest = "\n".join(f"ghost{i}" for i in range(50)) + "\n"
    g = run(manifest, {}, max_nodes=10)
    assert len(g.not_found) == 10 and g.truncated
