"""Runs one scan end to end and records its status.

pending -> running -> completed
                   -> failed (error_message set)

Runs as a FastAPI background task, so it opens its own DB session.
"""
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import sessionmaker

from app.analyzers.metadata_client import MetadataClient
from app.analyzers.pipeline import analyze
from app.analyzers.vulnerability_scanner import OSVClient
from app.models import Dependency, Finding, Scan

log = logging.getLogger(__name__)


def run_scan(scan_id: int, session_factory: sessionmaker, meta: MetadataClient, osv: OSVClient) -> None:
    with session_factory() as db:
        scan = db.get(Scan, scan_id)
        if scan is None:
            return
        scan.status, scan.started_at, scan.error_message = "running", datetime.now(timezone.utc), None
        db.commit()

        try:
            report = analyze(scan.manifest_filename, scan.manifest_content, meta, osv)
            _store(scan, report)
            scan.result = report
            scan.status = "completed"
            scan.error_message = None   # a restart may have marked it failed meanwhile
        except Exception as exc:  # one bad scan must not crash the server
            log.exception("scan %s failed", scan_id)
            db.rollback()
            scan = db.get(Scan, scan_id)
            scan.status = "failed"
            scan.error_message = f"{type(exc).__name__}: {exc}"[:2000]
        scan.completed_at = datetime.now(timezone.utc)
        db.commit()


def _store(scan: Scan, report: dict) -> None:
    """Copy the report into relational rows so they can be queried/filtered."""
    declared = {d["name"]: d["specifier"] for d in report["parse"]["deps"]}
    scan.dependencies.clear()
    scan.findings.clear()

    for n in report["graph"]["nodes"]:
        scan.dependencies.append(Dependency(
            package_name=n["name"], version_specifier=declared.get(n["name"], ""),
            resolved_version=n["version"], direct=n["direct"], depth=n["depth"],
        ))
    for c in report["conflicts"]:
        scan.findings.append(Finding(
            package_name=c["package"], finding_type="conflict", severity="HIGH",
            title=f"Version conflict on {c['package']}", description=c["message"],
        ))
    for v in report["vulnerabilities"]:
        scan.findings.append(Finding(
            package_name=v["package"], finding_type="vulnerability", severity=v["severity"],
            title=f"{v['id']}: {v['summary']}"[:500],
            description=f"{v['package']} {v['version']}; fixed in {', '.join(v['fixed_versions']) or 'n/a'}",
        ))
    for r in report["recommendations"]:
        if r["status"] != "up_to_date":
            scan.findings.append(Finding(
                package_name=r["package"], finding_type="recommendation", severity=None,
                title=f"{r['status']}: {r['package']} {r['current']}"
                      + (f" -> {r['suggested']}" if r["suggested"] else ""),
                description=r["reason"],
            ))
