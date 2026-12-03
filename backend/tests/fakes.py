"""In-memory stand-in for PyPI, so graph tests never touch the network."""
from packaging.version import Version

from app.analyzers.metadata_client import PackageNotFound


class FakeMetadataClient:
    """index = {"pkg": {"1.0": ["dep>=1"], "2.0": None}}  (None = no metadata)"""

    def __init__(self, index: dict[str, dict[str, list[str] | None]]):
        self.index = index

    def versions(self, name):
        if name not in self.index:
            raise PackageNotFound(name)
        return [Version(v) for v in self.index[name]]

    def requires(self, name, version):
        return self.index[name][str(version)]
