from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables or backend/.env."""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Postgres in docker-compose / production. Falls back to a local SQLite file if unset.
    database_url: str = "sqlite:///./dependency_doctor.db"
    max_upload_bytes: int = 256 * 1024
    http_timeout_seconds: float = 10.0
    # Built React app. Present in the Docker image; absent in local dev (Vite serves it).
    static_dir: Path = Path(__file__).resolve().parents[2] / "static"

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, url: str) -> str:
        # Hosting providers hand out "postgres://..." or "postgresql://...";
        # SQLAlchemy needs the driver named explicitly.
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url


settings = Settings()
