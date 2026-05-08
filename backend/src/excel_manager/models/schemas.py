from __future__ import annotations

from typing import Literal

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


class WorkbookHistoryItemData(BaseModel):
    id: int
    name: str
    full_path: str
    extension: str
    file_size: int | None
    last_modified_at: str | None
    created_at: str
    updated_at: str
    last_opened_at: str | None
    last_scanned_at: str | None
    detected_source: Literal["opened", "scanned", "both", "unknown"]


class WorkbookHistoryListData(BaseModel):
    items: list[WorkbookHistoryItemData]
    page: int
    page_size: int
    total_count: int
    total_pages: int
    has_previous: bool
    has_next: bool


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


ScanStatus = Literal["queued", "running", "success", "partial_success", "failed"]


class FolderScanRequest(BaseModel):
    target_path: str
    include_hidden: bool = False


class FolderScanAcceptedData(BaseModel):
    scan_run_id: int
    status: ScanStatus
    target_path: str
    message: str


class FolderScanRunData(BaseModel):
    scan_run_id: int
    status: ScanStatus
    target_path: str
    found_count: int
    registered_count: int
    error_count: int
    queued_at: str | None
    started_at: str | None
    finished_at: str | None


class FolderScanErrorData(BaseModel):
    target_path: str
    error_type: str | None
    error_message: str
    occurred_at: str | None


class FolderScanErrorsData(BaseModel):
    scan_run_id: int
    errors: list[FolderScanErrorData]


class WorkbookActionRequest(BaseModel):
    workbook_ids: list[str] = Field(default_factory=list)


class WorkbookHistoryDeleteRequest(BaseModel):
    workbook_ids: list[int] = Field(default_factory=list)


class WorkbookActionResultData(BaseModel):
    workbook_id: str
    status: Literal['success', 'failed']
    message: str
