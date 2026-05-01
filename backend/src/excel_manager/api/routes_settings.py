from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import ValidationError

from excel_manager.models.schemas import ApiResponse, ErrorInfo, RuntimeSettingsPatch
from excel_manager.services.settings_service import SettingsService

router = APIRouter()
service = SettingsService()


@router.get("/settings", response_model=ApiResponse)
async def get_settings(request: Request) -> ApiResponse:
    settings = request.app.state.state_store.get_settings()
    return ApiResponse(success=True, data=settings.model_dump(), error=None)


@router.put("/settings", response_model=ApiResponse)
async def put_settings(payload: RuntimeSettingsPatch, request: Request) -> ApiResponse:
    try:
        current = request.app.state.state_store.get_settings()
        updated = service.apply_patch(current, payload)
        request.app.state.state_store.update_settings(updated)
        return ApiResponse(success=True, data=updated.model_dump(), error=None)
    except ValidationError as exc:
        return ApiResponse(
            success=False,
            data=None,
            error=ErrorInfo(code="VALIDATION_ERROR", message=str(exc)),
        )
    except Exception as exc:  # noqa: BLE001
        return ApiResponse(
            success=False,
            data=None,
            error=ErrorInfo(code="UNEXPECTED_ERROR", message=str(exc)),
        )
