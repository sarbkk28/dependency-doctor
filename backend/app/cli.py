"""Command-line entry point.

Usage:
  python -m app.cli scan path/to/requirements.txt
  python -m app.cli scan path/to/requirements.txt --json report.json
  python -m app.cli scan path/to/requirements.txt --no-vulns     (offline-ish: skip OSV)
"""
import argparse
import json
import sys
from pathlib import Path

from packaging.specifiers import SpecifierSet

from app.analyzers import vulnerability_scanner
from app.analyzers.conflict_detector import dependency_tree, find_cycles
from app.analyzers.entities import ROOT
from app.analyzers.graph_builder import resolve
from app.analyzers.metadata_client import PyPIClient
from app.analyzers.parser import parse_manifest
from app.analyzers.recommendation_engine import recommend
from app.analyzers.report import build_report

MAX_BYTES = 256 * 1024
SEV_ICON = {"CRITICAL": "🟥", "HIGH": "🟧", "MODERATE": "🟨", "MEDIUM": "🟨", "LOW": "🟦"}
STATUS_ICON = {"upgrade": "⬆️ ", "blocked": "⛔", "vulnerable_no_safe_version": "🚨", "conflict": "❌", "up_to_date": "✅"}


def scan(path: Path, json_out: Path | None, check_vulns: bool) -> int:
    data = path.read_bytes()
    if len(data) > MAX_BYTES:
        print(f"File too large ({len(data)} bytes, max {MAX_BYTES})")
        return 2
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        print("File is not valid UTF-8")
        return 2

    # ---------- 1. parse ----------
    parsed = parse_manifest(path.name, text)
    print(f"\n📦 {len(parsed.deps)} declared dependencies in {path.name}")
    for name, lines in parsed.duplicates.items():
        print(f"  ⚠️  duplicate: {name} on lines {lines}")
    for e in parsed.unsupported:
        print(f"  ⏭️  skipped L{e.line}: {e.text.strip()} ({e.message})")
    for e in parsed.errors:
        print(f"  ❌ invalid L{e.line}: {e.text.strip()}")

    # ---------- 2. graph + conflicts ----------
    print("\n🔎 Resolving against PyPI (Python 3.12, Linux)...")
    meta = PyPIClient()
    graph = resolve(parsed.deps, meta)
    cycles = find_cycles(graph.edges)

    print(f"\n🌳 Dependency tree ({len(graph.nodes)} packages)")
    for indent, edge, again in dependency_tree(graph.edges):
        node = graph.nodes.get(edge.child)
        ver = node.version if node else "?"
        ok = node is not None and SpecifierSet(edge.specifier).contains(ver, prereleases=True)
        print(f"  {'   ' * indent}├─ {edge.child} {ver}   wants {edge.specifier or 'any'}"
              f"{'' if ok else '  ❌'}{'  (see above)' if again else ''}")

    if graph.conflicts:
        print(f"\n❌ {len(graph.conflicts)} conflict(s)")
        for c in graph.conflicts:
            print(f"  {c.package}:")
            for d in c.demands:
                who = "your project" if d.parent == ROOT else f"{d.parent} {d.parent_version}"
                print(f"     - {who} wants {d.specifier}")
    else:
        print("\n✅ No version conflicts")
    for cyc in cycles:
        print(f"🔁 cycle: {' -> '.join(cyc)}")
    for n in graph.not_found:
        print(f"❓ not on PyPI: {n}")
    for m in graph.missing_metadata:
        print(f"❓ no dependency metadata published: {m}")
    if graph.truncated:
        print("✂️  graph truncated (depth/node limit)")

    # ---------- 3. vulnerabilities ----------
    vulns, recs = [], []
    if check_vulns:
        print("\n🛡️  Checking OSV for known vulnerabilities...")
        osv = vulnerability_scanner.HttpOSVClient()
        pairs = [(n.name, n.version) for n in graph.nodes.values()]
        vulns = vulnerability_scanner.scan(pairs, osv)
        if vulns:
            print(f"\n🚨 {len(vulns)} vulnerabilit{'y' if len(vulns) == 1 else 'ies'}")
            for v in sorted(vulns, key=lambda v: (v.package, v.id)):
                cve = next((a for a in v.aliases if a.startswith("CVE-")), "")
                fix = ", ".join(v.fixed_versions) or "no fix listed"
                print(f"  {SEV_ICON.get(v.severity, '⬜')} {v.package} {v.version}  {v.id} {cve}  [{v.severity}]")
                print(f"       {v.summary[:90]}")
                print(f"       fixed in: {fix}")
        else:
            print("✅ No known vulnerabilities")

        # ---------- 4. recommendations ----------
        recs = recommend(graph, {v.package for v in vulns}, meta, osv)
        print("\n💡 Upgrade recommendations")
        for r in recs:
            if r.status == "up_to_date":
                continue
            target = f"→ {r.suggested}" if r.suggested else ""
            print(f"  {STATUS_ICON[r.status]} {r.package} {r.current} {target}   (latest {r.latest})")
            print(f"       {r.reason}")
        print(f"  ✅ {sum(r.status == 'up_to_date' for r in recs)} package(s) already up to date")

    if json_out:
        report = build_report(path.name, parsed, graph, cycles, vulns, recs)
        json_out.write_text(json.dumps(report, indent=2))
        print(f"\n📝 JSON report written to {json_out}")
    print()
    return 1 if (parsed.errors or graph.conflicts or vulns) else 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="dependency-doctor")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="analyse a requirements.txt or pyproject.toml")
    s.add_argument("file", type=Path)
    s.add_argument("--json", type=Path, help="write the full report to this file")
    s.add_argument("--no-vulns", action="store_true", help="skip OSV vulnerability + upgrade checks")
    args = ap.parse_args()
    return scan(args.file, args.json, not args.no_vulns)


if __name__ == "__main__":
    sys.exit(main())
