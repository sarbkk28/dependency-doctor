"""Plain data types shared by all analyzers. No FastAPI, no DB."""
from dataclasses import dataclass, field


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
