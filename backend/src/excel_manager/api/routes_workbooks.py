from __future__ import annotations

from fastapi import APIRouter, Request

from excel_manager.core.utils import to_api_datetime
from excel_manager.models.schemas import ApiResponse, CurrentWorkbooksData, WorkbookView

router = APIRouter()


@router.get("/workbooks/current", response_model=ApiResponse)
async def get_current_workbooks(request: Request) -> ApiResponse:
    state = request.app.state.state_store.get_snapshot()
    data = CurrentWorkbooksData(
        collected_at=to_api_datetime(state.collected_at),
        collection_interval_seconds=state.runtime_settings.collection_interval_seconds,
        last_error=state.last_error,
        workbooks=[WorkbookView(**wb) for wb in state.workbooks],
    )
    return ApiResponse(success=True, data=data.model_dump(), error=None)
