"""End-to-end API tests: in-memory SQLite + fake PyPI/OSV, no network."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (registers tables)
from app.api.deps import get_metadata_client, get_osv_client
from app.database.session import Base, get_db, get_session_factory
from app.main import app
from tests.fakes import FakeMetadataClient, FakeOSVClient

INDEX = {
    "requests": {"2.19.0": ["urllib3<1.24"], "2.32.0": ["urllib3>=1.21"]},
    "urllib3": {"1.23": [], "2.2.0": []},
}
OSV_HITS = {("requests", "2.19.0"): ["GHSA-x"]}
OSV_RECORDS = {"GHSA-x": {
    "id": "GHSA-x", "aliases": ["CVE-2018-1"], "summary": "creds leak",
    "database_specific": {"severity": "HIGH"},
    "affected": [{"package": {"ecosystem": "PyPI", "name": "requests"},
                  "ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": "2.20.0"}]}]}],
}}


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def _db():
        with factory() as s:
            yield s

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_session_factory] = lambda: factory
    app.dependency_overrides[get_metadata_client] = lambda: FakeMetadataClient(INDEX)
    app.dependency_overrides[get_osv_client] = lambda: FakeOSVClient(OSV_HITS, OSV_RECORDS)
    yield TestClient(app)
    app.dependency_overrides.clear()


def _upload(client, content=b"requests==2.19.0\nurllib3>=2\n", name="requirements.txt"):
    pid = client.post("/api/v1/projects", json={"name": "demo"}).json()["id"]
    return pid, client.post(f"/api/v1/projects/{pid}/upload", files={"file": (name, content)})


def test_full_scan_flow(client):
    pid, r = _upload(client)
    assert r.status_code == 201 and r.json()["status"] == "pending"
    sid = r.json()["id"]

    # results are not available before the scan runs
    assert client.get(f"/api/v1/scans/{sid}/conflicts").status_code == 409

    assert client.post(f"/api/v1/scans/{sid}/start").status_code == 202
    # TestClient runs background tasks before returning, so the scan is done now
    scan = client.get(f"/api/v1/scans/{sid}").json()
    assert scan["status"] == "completed", scan["error_message"]
    assert scan["summary"]["conflicts"] == 1 and scan["summary"]["vulnerabilities"] == 1

    deps = client.get(f"/api/v1/scans/{sid}/dependencies?limit=1").json()
    assert deps["total"] == 2 and len(deps["items"]) == 1

    assert client.get(f"/api/v1/scans/{sid}/conflicts").json()["conflicts"][0]["package"] == "urllib3"
    assert client.get(f"/api/v1/scans/{sid}/vulnerabilities").json()[0]["severity"] == "HIGH"
    recs = {r["package"]: r for r in client.get(f"/api/v1/scans/{sid}/recommendations").json()}
    assert recs["urllib3"]["status"] == "conflict"

    graph = client.get(f"/api/v1/scans/{sid}/graph").json()
    assert {n["name"] for n in graph["nodes"]} == {"requests", "urllib3"}

    report = client.get(f"/api/v1/scans/{sid}/report")
    assert "attachment" in report.headers["content-disposition"]
    assert report.json()["tool"] == "DependencyDoctor"

    history = client.get(f"/api/v1/projects/{pid}/scans").json()
    assert [s["id"] for s in history] == [sid]


def test_failed_scan_records_error(client):
    def broken():
        class Boom(FakeMetadataClient):
            def versions(self, name):
                raise RuntimeError("PyPI down")
        return Boom({})
    app.dependency_overrides[get_metadata_client] = broken
    _, r = _upload(client)
    sid = r.json()["id"]
    client.post(f"/api/v1/scans/{sid}/start")
    scan = client.get(f"/api/v1/scans/{sid}").json()
    assert scan["status"] == "failed" and "PyPI down" in scan["error_message"]


@pytest.mark.parametrize("name,content,code", [
    ("setup.py", b"print('hi')", 415),             # wrong file type
    ("requirements.txt", b"\xff\xfe\x00bad", 400),  # not UTF-8
    ("requirements.txt", b"a" * (256 * 1024 + 1), 413),  # too large
], ids=["wrong-type", "not-utf8", "too-large"])
def test_upload_validation(client, name, content, code):
    _, r = _upload(client, content, name)
    assert r.status_code == code


def test_not_found(client):
    assert client.get("/api/v1/scans/999").status_code == 404
    assert client.get("/api/v1/projects/999").status_code == 404
    r = client.post("/api/v1/projects/999/upload", files={"file": ("requirements.txt", b"x")})
    assert r.status_code == 404


def test_validation_error_on_empty_name(client):
    assert client.post("/api/v1/projects", json={"name": ""}).status_code == 422


def test_osv_outage_still_completes_with_warning(client):
    import httpx

    class DownOSV(FakeOSVClient):
        def query_batch(self, pairs):
            raise httpx.ConnectError("osv down")

    app.dependency_overrides[get_osv_client] = lambda: DownOSV({})
    _, r = _upload(client)
    sid = r.json()["id"]
    client.post(f"/api/v1/scans/{sid}/start")
    assert client.get(f"/api/v1/scans/{sid}").json()["status"] == "completed"
    report = client.get(f"/api/v1/scans/{sid}/report").json()
    assert report["vulnerabilities"] == [] and "OSV unreachable" in report["warnings"][0]
    assert report["conflicts"]   # graph results still delivered


def test_rejects_files_that_are_not_manifests(client):
    words = "\n".join(f"word{i}" for i in range(500)).encode()   # e.g. a dictionary file
    _, r = _upload(client, words)
    assert r.status_code == 422 and "limit is 200" in r.json()["detail"]
    _, r = _upload(client, b"# only comments\n\n")
    assert r.status_code == 422 and "no valid requirements" in r.json()["detail"]


def test_hosting_database_urls_get_psycopg_driver():
    from app.core.config import Settings
    assert Settings(database_url="postgres://u:p@h/db").database_url == "postgresql+psycopg://u:p@h/db"
    assert Settings(database_url="postgresql://u:p@h/db").database_url == "postgresql+psycopg://u:p@h/db"
    assert Settings(database_url="sqlite:///x.db").database_url == "sqlite:///x.db"
