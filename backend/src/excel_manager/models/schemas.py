from __future__ import annotations

from pydantic import BaseModel, Field


class ErrorInfo(BaseModel):
    code: str
    message: str
    occurred_at: str | None = None


class ApiResponse(BaseModel):
    success: bool
    data: dict | list | None
    error: ErrorInfo | None


class WorkbookView(BaseModel):
    name: str
    full_path: str | None
    saved: bool
    read_only: bool
    temporary_id: str | None = None


class CurrentWorkbooksData(BaseModel):
    collected_at: str | None
    collection_interval_seconds: int
    last_error: ErrorInfo | None
    workbooks: list[WorkbookView]


class RuntimeSettings(BaseModel):
    collection_interval_seconds: int = Field(ge=1)
    debug_logging: bool = False
    retry_count: int = Field(ge=0)
    retry_interval_seconds: int = Field(ge=0)


class RuntimeSettingsPatch(BaseModel):
    collection_interval_seconds: int | None = Field(default=None, ge=1)
    debug_logging: bool | None = None
    retry_count: int | None = Field(default=None, ge=0)
    retry_interval_seconds: int | None = Field(default=None, ge=0)
