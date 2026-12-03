import json

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session, sessionmaker

from app import repositories as repo
from app.api.deps import get_metadata_client, get_osv_client
from app.database.session import get_db, get_session_factory
from app.models import Scan
from app.schemas import DependencyOut, Page, ScanOut
from app.services.scan_service import run_scan

router = APIRouter(prefix="/api/v1/scans", tags=["scans"])


def _scan_or_404(db: Session, scan_id: int) -> Scan:
    scan = repo.get_scan(db, scan_id)
    if scan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "scan not found")
    return scan


def _completed(db: Session, scan_id: int) -> Scan:
    scan = _scan_or_404(db, scan_id)
    if scan.status != "completed":
        raise HTTPException(status.HTTP_409_CONFLICT, f"scan is {scan.status}, results not available")
    return scan


def _out(scan: Scan) -> ScanOut:
    out = ScanOut.model_validate(scan)
    out.summary = scan.result["summary"] if scan.result else None
    return out


@router.post("/{scan_id}/start", response_model=ScanOut, status_code=status.HTTP_202_ACCEPTED)
def start_scan(
    scan_id: int,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    session_factory: sessionmaker = Depends(get_session_factory),
    meta=Depends(get_metadata_client),
    osv=Depends(get_osv_client),
):
    """Returns immediately; poll GET /scans/{id} until status is completed or failed."""
    scan = _scan_or_404(db, scan_id)
    if scan.status == "running":
        raise HTTPException(status.HTTP_409_CONFLICT, "scan already running")
    scan.status = "pending"
    db.commit()
    background.add_task(run_scan, scan_id, session_factory, meta, osv)
    return _out(scan)


@router.get("/{scan_id}", response_model=ScanOut)
def get_scan(scan_id: int, db: Session = Depends(get_db)):
    return _out(_scan_or_404(db, scan_id))


@router.get("/{scan_id}/dependencies", response_model=Page)
def get_dependencies(
    scan_id: int,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    _completed(db, scan_id)
    total, rows = repo.list_dependencies(db, scan_id, limit, offset)
    items = [DependencyOut.model_validate(r).model_dump() for r in rows]
    return Page(total=total, limit=limit, offset=offset, items=items)


@router.get("/{scan_id}/graph")
def get_graph(scan_id: int, db: Session = Depends(get_db)):
    return _completed(db, scan_id).result["graph"]


@router.get("/{scan_id}/conflicts")
def get_conflicts(scan_id: int, db: Session = Depends(get_db)):
    r = _completed(db, scan_id).result
    return {"conflicts": r["conflicts"], "cycles": r["cycles"]}


@router.get("/{scan_id}/vulnerabilities")
def get_vulnerabilities(scan_id: int, db: Session = Depends(get_db)):
    return _completed(db, scan_id).result["vulnerabilities"]


@router.get("/{scan_id}/recommendations")
def get_recommendations(scan_id: int, db: Session = Depends(get_db)):
    return _completed(db, scan_id).result["recommendations"]


@router.get("/{scan_id}/report")
def download_report(scan_id: int, db: Session = Depends(get_db)):
    scan = _completed(db, scan_id)
    return Response(
        content=json.dumps(scan.result, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="dependency-report-scan-{scan_id}.json"'},
    )
