"""Injectable dependencies. Tests override these with fakes."""
from functools import lru_cache

from app.analyzers.metadata_client import PyPIClient
from app.analyzers.vulnerability_scanner import HttpOSVClient
from app.core.config import settings


@lru_cache
def get_metadata_client() -> PyPIClient:
    return PyPIClient(timeout=settings.http_timeout_seconds)   # shared cache across scans


@lru_cache
def get_osv_client() -> HttpOSVClient:
    return HttpOSVClient(timeout=settings.http_timeout_seconds)
