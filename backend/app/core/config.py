from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables or backend/.env."""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Postgres in docker-compose. Falls back to a local SQLite file if unset.
    database_url: str = "sqlite:///./dependency_doctor.db"
    max_upload_bytes: int = 256 * 1024
    http_timeout_seconds: float = 10.0


settings = Settings()
