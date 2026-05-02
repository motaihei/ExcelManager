from __future__ import annotations

import logging
import os

from fastapi import APIRouter, Request

from excel_manager.core.utils import now_jst, to_api_datetime
from excel_manager.models.schemas import (
    ApiResponse,
    ErrorInfo,
    FolderScanAcceptedData,
    FolderScanErrorData,
    FolderScanErrorsData,
    FolderScanRequest,
    FolderScanRunData,
)

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/folders/scan", response_model=ApiResponse)
async def post_folder_scan(payload: FolderScanRequest, request: Request) -> ApiResponse:
    try:
        target_path = payload.target_path.strip()
        if not target_path:
            logger.warning(
                "Folder scan validation failed: scan_run_id=None code=VALIDATION_ERROR target_path=%s include_hidden=%s",
                payload.target_path,
                payload.include_hidden,
            )
            return _error("VALIDATION_ERROR", "target_path is required.")
        if not os.path.exists(target_path) or not os.path.isdir(target_path):
            logger.warning(
                "Folder scan validation failed: scan_run_id=None code=INVALID_PATH target_path=%s include_hidden=%s",
                target_path,
                payload.include_hidden,
            )
            return _error("INVALID_PATH", "target_path must be an existing folder.")

        manager = request.app.state.scan_job_manager
        start_result = manager.start_or_get(target_path, payload.include_hidden)
        record = start_result.record
        if start_result.reused:
            logger.info(
                "Folder scan reused by API: scan_run_id=%s target_path=%s include_hidden=%s status=%s",
                record.scan_run_id,
                record.target_path,
                record.include_hidden,
                record.status,
            )
        else:
            logger.info(
                "Folder scan accepted: scan_run_id=%s target_path=%s include_hidden=%s status=%s",
                record.scan_run_id,
                record.target_path,
                record.include_hidden,
                record.status,
            )
        data = FolderScanAcceptedData(
            scan_run_id=record.scan_run_id,
            status=record.status,
            target_path=record.target_path,
            message="Folder scan has been accepted.",
        )
        return ApiResponse(success=True, data=data.model_dump(), error=None)
    except Exception as exc:  # noqa: BLE001
        logger.exception(
            "Folder scan API failed: scan_run_id=None target_path=%s include_hidden=%s",
            getattr(payload, "target_path", None),
            getattr(payload, "include_hidden", None),
        )
        return _error("UNEXPECTED_ERROR", str(exc))


@router.get("/folders/scan-runs/{scan_run_id}", response_model=ApiResponse)
async def get_folder_scan_run(scan_run_id: int, request: Request) -> ApiResponse:
    try:
        manager = request.app.state.scan_job_manager
        record = manager.get_scan_run(scan_run_id)
        if record is None:
            return _error("NOT_FOUND", "Folder scan run was not found.")

        data = FolderScanRunData(
            scan_run_id=record.scan_run_id,
            status=record.status,
            target_path=record.target_path,
            found_count=record.found_count,
            registered_count=record.registered_count,
            error_count=record.error_count,
            queued_at=record.queued_at,
            started_at=record.started_at,
            finished_at=record.finished_at,
        )
        return ApiResponse(success=True, data=data.model_dump(), error=None)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Folder scan run lookup failed: scan_run_id=%s", scan_run_id)
        return _error("UNEXPECTED_ERROR", str(exc))


@router.get("/folders/scan-runs/{scan_run_id}/errors", response_model=ApiResponse)
async def get_folder_scan_errors(scan_run_id: int, request: Request) -> ApiResponse:
    try:
        manager = request.app.state.scan_job_manager
        record = manager.get_scan_run(scan_run_id)
        if record is None:
            return _error("NOT_FOUND", "Folder scan run was not found.")

        repository = request.app.state.folder_scan_repository
        errors = [
            FolderScanErrorData(
                target_path=error.target_path,
                error_type=error.error_type,
                error_message=error.error_message,
                occurred_at=error.occurred_at,
            )
            for error in repository.list_scan_errors(scan_run_id)
        ]
        data = FolderScanErrorsData(scan_run_id=scan_run_id, errors=errors)
        return ApiResponse(success=True, data=data.model_dump(), error=None)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Folder scan errors lookup failed: scan_run_id=%s", scan_run_id)
        return _error("UNEXPECTED_ERROR", str(exc))


def _error(code: str, message: str) -> ApiResponse:
    return ApiResponse(
        success=False,
        data=None,
        error=ErrorInfo(code=code, message=message, occurred_at=to_api_datetime(now_jst())),
    )
