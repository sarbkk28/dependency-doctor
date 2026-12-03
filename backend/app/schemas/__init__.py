"""Pydantic request/response shapes. Keep DB models out of the HTTP contract."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    created_at: datetime


class ScanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    status: str
    manifest_filename: str
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    summary: dict | None = None


class DependencyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    package_name: str
    version_specifier: str
    resolved_version: str
    direct: bool
    depth: int


class Page(BaseModel):
    total: int
    limit: int
    offset: int
    items: list
