import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app import repositories as repo
from app.api.routes import projects, scans
from app.core.config import settings
from app.database.session import SessionLocal

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Scans are background tasks in this process; any left "running" from a
    # previous process are dead. Mark them failed so clients stop polling.
    try:
        with SessionLocal() as db:
            n = repo.fail_stale_scans(db)
            if n:
                logging.info("marked %d stale scan(s) as failed", n)
    except Exception:
        logging.warning("could not check for stale scans (database not migrated yet?)")
    yield


app = FastAPI(
    title="DependencyDoctor",
    description="Analyse Python dependency manifests: graph, conflicts, vulnerabilities, upgrades.",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],   # Vite dev server (Step 5)
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(projects.router)
app.include_router(scans.router)


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok"}


# ---------- web UI ----------
# In the Docker image the built React app lives in backend/static and FastAPI
# serves it, so the whole product is one container on one port. In local dev
# there is no static folder (Vite serves the UI), so "/" points at the API docs.
if settings.static_dir.is_dir():
    app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="ui")
else:
    @app.get("/", include_in_schema=False)
    def root():
        return RedirectResponse("/docs")
