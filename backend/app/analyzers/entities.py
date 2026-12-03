"""Plain data types shared by all analyzers. No FastAPI, no DB."""
from dataclasses import dataclass, field


# ---------- Module A: parsing ----------

@dataclass
class DeclaredDep:
    """One dependency as written in the user's manifest."""
    name: str                 # PEP 503 canonical name, e.g. "django"
    specifier: str            # e.g. ">=2.28,<3" ("" means any version)
    extras: list[str]         # e.g. ["socks"] for requests[socks]
    marker: str | None        # e.g. 'python_version < "3.10"'
    line: int                 # line number in the file (1-based)
    raw: str                  # original text, for error messages


@dataclass
class ParseError:
    line: int
    text: str
    message: str


@dataclass
class ParseResult:
    deps: list[DeclaredDep] = field(default_factory=list)
    errors: list[ParseError] = field(default_factory=list)
    unsupported: list[ParseError] = field(default_factory=list)  # -r, -e, URLs...
    duplicates: dict[str, list[int]] = field(default_factory=dict)  # name -> lines


# ---------- Module B: graph & conflicts ----------

ROOT = "<root>"   # the user's project; parent of every direct dependency


@dataclass
class Node:
    name: str
    version: str
    direct: bool      # declared by the user (has ROOT as a parent)
    depth: int        # shortest distance from ROOT (direct deps = 1)


@dataclass(frozen=True)
class Edge:
    parent: str       # package name, or ROOT
    child: str
    specifier: str    # what the parent asked for, e.g. "<1.24,>=1.21.1"


@dataclass
class Demand:
    """One package asking for a version range of another."""
    parent: str
    parent_version: str | None   # None for ROOT
    specifier: str


@dataclass
class Conflict:
    package: str
    demands: list[Demand]
    message: str


@dataclass
class GraphResult:
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)
    conflicts: list[Conflict] = field(default_factory=list)
    cycles: list[list[str]] = field(default_factory=list)
    not_found: list[str] = field(default_factory=list)          # not on PyPI
    missing_metadata: list[str] = field(default_factory=list)   # "pkg==ver" with no requires_dist
    truncated: bool = False                                      # hit depth / node cap
    restarts: int = 0                                            # resolver restarts used


# ---------- Module C: vulnerabilities ----------

@dataclass
class Vulnerability:
    id: str                       # e.g. GHSA-x84v-xcm2-53pg
    aliases: list[str]            # e.g. CVE-2018-18074, PYSEC-...
    package: str
    version: str                  # the affected version we resolved
    summary: str
    severity: str                 # LOW / MODERATE / HIGH / CRITICAL / UNKNOWN
    affected_ranges: list[str]
    fixed_versions: list[str]
    source: str                   # "OSV"
    fetched_at: str               # ISO timestamp, UTC


# ---------- Module D: recommendations ----------

@dataclass
class Recommendation:
    package: str
    current: str
    latest: str
    suggested: str | None
    status: str       # upgrade | blocked | conflict | vulnerable_no_safe_version | up_to_date
    direct: bool
    reason: str
