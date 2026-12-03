"""Command-line entry point.

Usage:  python -m app.cli scan path/to/requirements.txt
"""
import sys
from pathlib import Path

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

    result = parse_manifest(path.name, text)

    print(f"\n📦 {len(result.deps)} dependencies in {path.name}\n")
    for d in result.deps:
        extras = f"[{','.join(d.extras)}]" if d.extras else ""
        spec = d.specifier or "(any)"
        marker = f"  ; {d.marker}" if d.marker else ""
        print(f"  L{d.line:<3} {d.name + extras:<20} {spec}{marker}")

    if result.duplicates:
        print("\n⚠️  Duplicates")
        for name, lines in result.duplicates.items():
            print(f"  {name}: lines {lines}")
    if result.unsupported:
        print("\n⏭️  Skipped (unsupported)")
        for e in result.unsupported:
            print(f"  L{e.line}: {e.text.strip()}  ({e.message})")
    if result.errors:
        print("\n❌ Errors")
        for e in result.errors:
            print(f"  L{e.line}: {e.text.strip()}")
            print(f"        {e.message.splitlines()[0]}")
    print()
    return 1 if result.errors else 0


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] != "scan":
        print(__doc__)
        return 2
    return scan(Path(sys.argv[2]))


if __name__ == "__main__":
    sys.exit(main())
