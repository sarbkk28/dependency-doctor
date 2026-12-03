import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import repositories as repo
from app.api.routes import projects, scans
from app.database.session import SessionLocal

logging.basicConfig(level=logging.INFO)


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
    version="0.4.0",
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


from fastapi.responses import RedirectResponse


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/docs")
