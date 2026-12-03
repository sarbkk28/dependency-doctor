"""Database queries only. No HTTP, no analysis logic."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Dependency, Project, Scan


def create_project(db: Session, name: str) -> Project:
    project = Project(name=name)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def get_project(db: Session, project_id: int) -> Project | None:
    return db.get(Project, project_id)


def create_scan(db: Session, project_id: int, filename: str, content: str) -> Scan:
    scan = Scan(project_id=project_id, manifest_filename=filename, manifest_content=content)
    db.add(scan)
    db.commit()
    db.refresh(scan)
    return scan


def get_scan(db: Session, scan_id: int) -> Scan | None:
    return db.get(Scan, scan_id)


def list_scans(db: Session, project_id: int) -> list[Scan]:
    return list(db.scalars(select(Scan).where(Scan.project_id == project_id).order_by(Scan.id.desc())))


def list_dependencies(db: Session, scan_id: int, limit: int, offset: int) -> tuple[int, list[Dependency]]:
    total = db.scalar(select(func.count()).select_from(Dependency).where(Dependency.scan_id == scan_id))
    rows = db.scalars(
        select(Dependency).where(Dependency.scan_id == scan_id)
        .order_by(Dependency.depth, Dependency.package_name).limit(limit).offset(offset)
    )
    return total or 0, list(rows)


def fail_stale_scans(db: Session) -> int:
    """Scans left 'running' by a crash or restart will never finish."""
    stale = list(db.scalars(select(Scan).where(Scan.status == "running")))
    for s in stale:
        s.status, s.error_message = "failed", "interrupted by server restart"
    db.commit()
    return len(stale)
