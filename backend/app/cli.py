"""Command-line entry point.

Usage:  python -m app.cli scan path/to/requirements.txt
"""
import sys
from pathlib import Path

from packaging.specifiers import SpecifierSet

from app.analyzers.conflict_detector import dependency_tree, find_cycles
from app.analyzers.graph_builder import resolve
from app.analyzers.metadata_client import PyPIClient
from app.analyzers.parser import parse_manifest

MAX_BYTES = 256 * 1024


def scan(path: Path) -> int:
    data = path.read_bytes()
    if len(data) > MAX_BYTES:
        print(f"File too large ({len(data)} bytes, max {MAX_BYTES})")
        return 2
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        print("File is not valid UTF-8")
        return 2

    # ---------- Step 1: parse ----------
    parsed = parse_manifest(path.name, text)
    print(f"\n📦 {len(parsed.deps)} declared dependencies in {path.name}")
    if parsed.duplicates:
        for name, lines in parsed.duplicates.items():
            print(f"  ⚠️  duplicate: {name} on lines {lines}")
    for e in parsed.unsupported:
        print(f"  ⏭️  skipped L{e.line}: {e.text.strip()} ({e.message})")
    for e in parsed.errors:
        print(f"  ❌ invalid L{e.line}: {e.text.strip()}")

    # ---------- Step 2: resolve graph ----------
    print("\n🔎 Resolving against PyPI (Python 3.12, Linux)...")
    graph = resolve(parsed.deps, PyPIClient())

    print(f"\n🌳 Dependency tree ({len(graph.nodes)} packages)")
    for indent, edge, again in dependency_tree(graph.edges):
        node = graph.nodes.get(edge.child)
        ver = node.version if node else "?"
        ok = node is not None and SpecifierSet(edge.specifier).contains(ver, prereleases=True)
        mark = "" if ok else "  ❌"
        more = "  (see above)" if again else ""
        print(f"  {'   ' * indent}├─ {edge.child} {ver}   wants {edge.specifier or 'any'}{mark}{more}")

    if graph.conflicts:
        print(f"\n❌ {len(graph.conflicts)} conflict(s)")
        for c in graph.conflicts:
            print(f"  {c.package}:")
            for d in c.demands:
                who = "your project" if d.parent == "<root>" else f"{d.parent} {d.parent_version}"
                print(f"     - {who} wants {d.specifier}")
    else:
        print("\n✅ No version conflicts")

    for cyc in find_cycles(graph.edges):
        print(f"🔁 cycle: {' -> '.join(cyc)}")
    for n in graph.not_found:
        print(f"❓ not on PyPI: {n}")
    for m in graph.missing_metadata:
        print(f"❓ no dependency metadata published: {m}")
    if graph.truncated:
        print("✂️  graph truncated (depth/node limit)")
    print()
    return 1 if (parsed.errors or graph.conflicts) else 0


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] != "scan":
        print(__doc__)
        return 2
    return scan(Path(sys.argv[2]))


if __name__ == "__main__":
    sys.exit(main())
