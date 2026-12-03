"""Module A: parse requirements.txt and pyproject.toml into DeclaredDep objects.

Uploaded files are treated as DATA. Nothing here executes or installs anything.
"""
import tomllib

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

from .entities import DeclaredDep, ParseError, ParseResult


def _strip_comment(line: str) -> str:
    # pip treats " #" (whitespace + hash) as a comment start; a bare "#" at
    # column 0 is a full-line comment. "pkg#egg" inside URLs is not a comment.
    if line.lstrip().startswith("#"):
        return ""
    idx = line.find(" #")
    return (line[:idx] if idx != -1 else line).strip()


def _add(result: ParseResult, req: Requirement, line_no: int, raw: str) -> None:
    name = canonicalize_name(req.name)
    dep = DeclaredDep(
        name=name,
        specifier=str(req.specifier),
        extras=sorted(req.extras),
        marker=str(req.marker) if req.marker else None,
        line=line_no,
        raw=raw,
    )
    seen_lines = [d.line for d in result.deps if d.name == name]
    if seen_lines:
        result.duplicates.setdefault(name, seen_lines).append(line_no)
    result.deps.append(dep)


def parse_requirements_txt(text: str) -> ParseResult:
    result = ParseResult()
    for line_no, raw in enumerate(text.splitlines(), start=1):
        line = _strip_comment(raw)
        if not line:
            continue
        # Options (-r, -e, --index-url, ...) are reported, never followed.
        if line.startswith("-"):
            result.unsupported.append(ParseError(line_no, raw, "pip option not supported"))
            continue
        try:
            req = Requirement(line)
        except InvalidRequirement as exc:
            result.errors.append(ParseError(line_no, raw, str(exc)))
            continue
        if req.url:
            result.unsupported.append(ParseError(line_no, raw, "URL/VCS requirement not supported"))
            continue
        _add(result, req, line_no, raw)
    return result


def parse_pyproject_toml(text: str) -> ParseResult:
    result = ParseResult()
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        result.errors.append(ParseError(0, "", f"invalid TOML: {exc}"))
        return result

    project = data.get("project", {})
    entries: list[str] = list(project.get("dependencies", []))
    for group in project.get("optional-dependencies", {}).values():
        entries.extend(group)

    # TOML gives no reliable line numbers; use the entry index instead.
    for i, raw in enumerate(entries, start=1):
        try:
            req = Requirement(raw)
        except InvalidRequirement as exc:
            result.errors.append(ParseError(i, raw, str(exc)))
            continue
        _add(result, req, i, raw)
    return result


def parse_manifest(filename: str, text: str) -> ParseResult:
    """Pick a parser from the file name."""
    if filename.endswith(".toml"):
        return parse_pyproject_toml(text)
    if filename.endswith(".txt"):
        return parse_requirements_txt(text)
    raise ValueError(f"unsupported manifest type: {filename}")
