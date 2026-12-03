from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app import repositories as repo
from app.analyzers.parser import parse_manifest
from app.core.config import settings
from app.database.session import get_db
from app.schemas import ProjectCreate, ProjectOut, ScanOut

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])

ALLOWED_SUFFIXES = (".txt", ".toml")
MAX_DECLARED = 200   # real manifests rarely exceed ~100 direct dependencies


def _project_or_404(db: Session, project_id: int):
    project = repo.get_project(db, project_id)
    if project is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "project not found")
    return project


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(body: ProjectCreate, db: Session = Depends(get_db)):
    return repo.create_project(db, body.name)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, db: Session = Depends(get_db)):
    return _project_or_404(db, project_id)


@router.get("/{project_id}/scans", response_model=list[ScanOut])
def scan_history(project_id: int, db: Session = Depends(get_db)):
    _project_or_404(db, project_id)
    return repo.list_scans(db, project_id)


@router.post("/{project_id}/upload", response_model=ScanOut, status_code=status.HTTP_201_CREATED)
async def upload_manifest(project_id: int, file: UploadFile, db: Session = Depends(get_db)):
    """Store the manifest as text and create a pending scan. Nothing is executed."""
    _project_or_404(db, project_id)

    name = file.filename or ""
    if not name.endswith(ALLOWED_SUFFIXES):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                            "upload a requirements .txt or a pyproject .toml file")

    data = await file.read(settings.max_upload_bytes + 1)   # never read more than the limit
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE,
                            f"file larger than {settings.max_upload_bytes} bytes")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "file must be UTF-8 text")

    # Cheap sanity check before queueing a scan that may make hundreds of
    # network calls: is this actually a dependency manifest?
    parsed = parse_manifest(name, text)
    if not parsed.deps:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "no valid requirements found in this file")
    if len(parsed.deps) > MAX_DECLARED:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            f"{len(parsed.deps)} dependencies declared; the limit is {MAX_DECLARED}. "
                            "Is this really a requirements file?")
    return repo.create_scan(db, project_id, name, text)
