"""Where dependency information comes from.

The graph builder only depends on the MetadataClient *interface*. Production
uses PyPIClient (HTTP, read-only, nothing installed). Tests use an in-memory
fake, so the algorithm can be tested without the network.
"""
from typing import Protocol

import httpx
from packaging.version import InvalidVersion, Version

PYPI_URL = "https://pypi.org/pypi"


class PackageNotFound(Exception):
    pass


class MetadataClient(Protocol):
    def versions(self, name: str) -> list[Version]:
        """All installable stable versions, any order. Raises PackageNotFound."""
        ...

    def requires(self, name: str, version: Version) -> list[str] | None:
        """PEP 508 requirement strings for that release.
        None means the release published no metadata (unknown, not 'no deps')."""
        ...


class PyPIClient:
    """Reads PyPI's JSON API. Responses are cached per process."""

    def __init__(self, timeout: float = 10.0):
        self._http = httpx.Client(timeout=timeout, follow_redirects=True)
        self._versions: dict[str, list[Version]] = {}
        self._requires: dict[tuple[str, str], list[str] | None] = {}

    def _get(self, url: str) -> dict:
        resp = self._http.get(url)
        if resp.status_code == 404:
            raise PackageNotFound(url)
        resp.raise_for_status()
        return resp.json()

    def versions(self, name: str) -> list[Version]:
        if name not in self._versions:
            data = self._get(f"{PYPI_URL}/{name}/json")
            out = []
            for raw, files in data.get("releases", {}).items():
                # Skip releases with no files, or where every file was yanked.
                if not files or all(f.get("yanked") for f in files):
                    continue
                try:
                    v = Version(raw)
                except InvalidVersion:
                    continue
                if not v.is_prerelease:
                    out.append(v)
            self._versions[name] = out
        return self._versions[name]

    def requires(self, name: str, version: Version) -> list[str] | None:
        key = (name, str(version))
        if key not in self._requires:
            data = self._get(f"{PYPI_URL}/{name}/{version}/json")
            reqs = data.get("info", {}).get("requires_dist")
            if reqs is None:
                # PyPI returns null both for "no dependencies" and "unknown".
                # Wheels always carry full metadata, so with a wheel null means
                # "no dependencies". Sdist-only releases stay unknown (None).
                has_wheel = any(f.get("packagetype") == "bdist_wheel" for f in data.get("urls", []))
                reqs = [] if has_wheel else None
            self._requires[key] = reqs
        return self._requires[key]
