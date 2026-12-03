from app.analyzers.parser import parse_pyproject_toml, parse_requirements_txt


def test_basic_lines():
    r = parse_requirements_txt("fastapi==0.115.0\nrequests>=2.28.0\nnumpy\n")
    assert [d.name for d in r.deps] == ["fastapi", "requests", "numpy"]
    assert r.deps[0].specifier == "==0.115.0"
    assert r.deps[2].specifier == ""
    assert not r.errors


def test_names_are_canonicalized():
    r = parse_requirements_txt("Django_Rest.Framework>=3\n")
    assert r.deps[0].name == "django-rest-framework"


def test_comments_and_blank_lines_ignored():
    r = parse_requirements_txt("# header\n\nrequests==2.31.0  # pinned\n")
    assert len(r.deps) == 1
    assert r.deps[0].specifier == "==2.31.0"


def test_malformed_line_reported_without_stopping():
    r = parse_requirements_txt("requests==2.31.0\nnot a valid line!!\nnumpy\n")
    assert [d.name for d in r.deps] == ["requests", "numpy"]
    assert len(r.errors) == 1 and r.errors[0].line == 2


def test_duplicates_detected():
    r = parse_requirements_txt("fastapi==0.115.0\nFastAPI>=0.110\n")
    assert r.duplicates == {"fastapi": [1, 2]}


def test_extras_and_markers():
    r = parse_requirements_txt('requests[socks]>=2 ; python_version < "3.10"\n')
    d = r.deps[0]
    assert d.extras == ["socks"]
    assert d.marker == 'python_version < "3.10"'


def test_options_and_urls_are_skipped_not_followed():
    text = "-r other.txt\n-e .\npkg @ https://example.com/pkg.whl\nrequests\n"
    r = parse_requirements_txt(text)
    assert [d.name for d in r.deps] == ["requests"]
    assert len(r.unsupported) == 3


def test_empty_file():
    r = parse_requirements_txt("")
    assert r.deps == [] and r.errors == []


def test_pyproject():
    toml = """
[project]
name = "demo"
dependencies = ["fastapi>=0.110", "pandas==2.2.0"]
[project.optional-dependencies]
dev = ["pytest>=8"]
"""
    r = parse_pyproject_toml(toml)
    assert [d.name for d in r.deps] == ["fastapi", "pandas", "pytest"]


def test_invalid_toml():
    r = parse_pyproject_toml("[project\n")
    assert r.errors and not r.deps
