from __future__ import annotations

import logging
import os
import re
from datetime import datetime

from fastapi import APIRouter, Request

from excel_manager.core.utils import now_jst, to_api_datetime
from excel_manager.models.schemas import (
    ApiResponse,
    CurrentWorkbooksData,
    ErrorInfo,
    WorkbookActionRequest,
    WorkbookActionResultData,
    WorkbookHistoryItemData,
    WorkbookHistoryDeleteRequest,
    WorkbookHistoryListData,
    WorkbookView,
)
from excel_manager.services.workbook_actions import ActionTarget, WorkbookActionsService

router = APIRouter()
logger = logging.getLogger(__name__)
actions_service = WorkbookActionsService()

ALLOWED_PAGE_SIZES = {20, 50, 100}
ALLOWED_SEARCH_TARGETS = {'name', 'full_path', 'both'}
ALLOWED_SOURCE_FILTERS = {'all', 'opened', 'scanned'}
ALLOWED_SORT_KEYS = {
    'name',
    'full_path',
    'extension',
    'file_size',
    'last_modified_at',
    'created_at',
    'updated_at',
    'last_opened_at',
    'last_scanned_at',
}
ALLOWED_SORT_DIRECTIONS = {'asc', 'desc'}
ALLOWED_DATE_FIELDS = {
    'updated_at',
    'created_at',
    'last_opened_at',
    'last_scanned_at',
    'last_modified_at',
}
ALLOWED_EXTENSIONS = {'.xlsx', '.xlsm', '.xls', '.xlsb'}


@router.get('/workbooks/current', response_model=ApiResponse)
async def get_current_workbooks(request: Request) -> ApiResponse:
    state = request.app.state.state_store.get_snapshot()
    data = CurrentWorkbooksData(
        collected_at=to_api_datetime(state.collected_at),
        collection_interval_seconds=state.runtime_settings.collection_interval_seconds,
        last_error=state.last_error,
        workbooks=[WorkbookView(**wb) for wb in state.workbooks],
    )
    return ApiResponse(success=True, data=data.model_dump(), error=None)


@router.get('/workbooks/history', response_model=ApiResponse)
async def get_workbook_history(
    request: Request,
    page: int = 1,
    page_size: int = 50,
    query: str = '',
    search_target: str = 'both',
    regex: bool = False,
    case_sensitive: bool = False,
    source_filter: str = 'all',
    extensions: str = 'all',
    date_from: str | None = None,
    date_to: str | None = None,
    date_field: str = 'updated_at',
    sort_key: str = 'updated_at',
    sort_direction: str = 'desc',
) -> ApiResponse:
    try:
        validation_error = _validate_inputs(
            page=page,
            page_size=page_size,
            query=query,
            search_target=search_target,
            source_filter=source_filter,
            date_from=date_from,
            date_to=date_to,
            date_field=date_field,
            sort_key=sort_key,
            sort_direction=sort_direction,
        )
        if validation_error:
            return validation_error

        normalized_query = query.strip()
        normalized_extensions = _normalize_extensions(extensions)
        if normalized_extensions is None:
            return _error('VALIDATION_ERROR', 'extensions is invalid.')

        regex_compiled: re.Pattern[str] | None = None
        if regex and normalized_query:
            regex_error = _validate_regex_pattern(normalized_query)
            if regex_error:
                return _error('VALIDATION_ERROR', regex_error)
            flags = 0 if case_sensitive else re.IGNORECASE
            try:
                regex_compiled = re.compile(normalized_query, flags)
            except re.error:
                return _error('VALIDATION_ERROR', '正規表現が不正です。検索条件を修正してください。')

        repository = request.app.state.workbook_repository
        result = repository.list_workbook_history(
            page=page,
            page_size=page_size,
            query=normalized_query,
            search_target=search_target,
            regex=regex,
            case_sensitive=case_sensitive,
            source_filter=source_filter,
            extensions=normalized_extensions,
            date_from=date_from,
            date_to=date_to,
            date_field=date_field,
            sort_key=sort_key,
            sort_direction=sort_direction,
            regex_compiled=regex_compiled,
        )

        data = WorkbookHistoryListData(
            items=[WorkbookHistoryItemData(**item.__dict__) for item in result.items],
            page=result.page,
            page_size=result.page_size,
            total_count=result.total_count,
            total_pages=result.total_pages,
            has_previous=result.has_previous,
            has_next=result.has_next,
        )
        return ApiResponse(success=True, data=data.model_dump(), error=None)
    except Exception as exc:  # noqa: BLE001
        logger.exception('Workbook history API failed')
        return _error('UNEXPECTED_ERROR', str(exc))


def _validate_inputs(
    *,
    page: int,
    page_size: int,
    query: str,
    search_target: str,
    source_filter: str,
    date_from: str | None,
    date_to: str | None,
    date_field: str,
    sort_key: str,
    sort_direction: str,
) -> ApiResponse | None:
    if page < 1:
        return _error('VALIDATION_ERROR', 'page must be >= 1.')
    if page_size not in ALLOWED_PAGE_SIZES:
        return _error('VALIDATION_ERROR', 'page_size is invalid.')
    if len(query.strip()) > 256:
        return _error('VALIDATION_ERROR', 'query is too long.')
    if search_target not in ALLOWED_SEARCH_TARGETS:
        return _error('VALIDATION_ERROR', 'search_target is invalid.')
    if source_filter not in ALLOWED_SOURCE_FILTERS:
        return _error('VALIDATION_ERROR', 'source_filter is invalid.')
    if date_field not in ALLOWED_DATE_FIELDS:
        return _error('VALIDATION_ERROR', 'date_field is invalid.')
    if sort_key not in ALLOWED_SORT_KEYS:
        return _error('VALIDATION_ERROR', 'sort_key is invalid.')
    if sort_direction not in ALLOWED_SORT_DIRECTIONS:
        return _error('VALIDATION_ERROR', 'sort_direction is invalid.')
    if date_from and not _is_valid_date(date_from):
        return _error('VALIDATION_ERROR', 'date_from is invalid.')
    if date_to and not _is_valid_date(date_to):
        return _error('VALIDATION_ERROR', 'date_to is invalid.')
    return None


def _is_valid_date(value: str) -> bool:
    try:
        datetime.strptime(value, '%Y-%m-%d')
    except ValueError:
        return False
    return True


def _normalize_extensions(raw_value: str) -> list[str] | None:
    value = raw_value.strip()
    if not value or value == 'all':
        return []

    parts = [part.strip().lower() for part in value.split(',') if part.strip()]
    if not parts:
        return []

    normalized = []
    for part in parts:
        ext = part if part.startswith('.') else f'.{part}'
        if ext not in ALLOWED_EXTENSIONS:
            return None
        if ext not in normalized:
            normalized.append(ext)

    if len(normalized) == len(ALLOWED_EXTENSIONS):
        return []
    return normalized


def _validate_regex_pattern(pattern: str) -> str | None:
    if len(pattern) > 256:
        return 'query is too long.'

    lowered = pattern.lower()
    dangerous_tokens = ['(?r', '(?p', '(?0', '(?1']
    if any(token in lowered for token in dangerous_tokens):
        return '危険な正規表現パターンは使用できません。'

    nested_quantifier = re.search(r'\([^)]*[+*][^)]*\)[+*{]', pattern)
    if nested_quantifier:
        return '危険な正規表現パターンは使用できません。'

    repeated_wildcards = re.search(r'(\.\*){2,}|(\.\+){2,}', pattern)
    if repeated_wildcards:
        return '危険な正規表現パターンは使用できません。'

    return None


def _error(code: str, message: str) -> ApiResponse:
    return ApiResponse(
        success=False,
        data=None,
        error=ErrorInfo(code=code, message=message, occurred_at=to_api_datetime(now_jst())),
    )


def _select_targets(request: Request, workbook_ids: list[str]) -> list[ActionTarget]:
    state = request.app.state.state_store.get_snapshot()
    by_id: dict[str, ActionTarget] = {}
    for wb in state.workbooks:
        workbook_id = wb.get('full_path') or wb.get('temporary_id')
        if not workbook_id:
            continue
        by_id[workbook_id] = ActionTarget(
            workbook_id=str(workbook_id),
            name=str(wb.get('name') or ''),
            full_path=str(wb['full_path']) if wb.get('full_path') else None,
        )

    if not workbook_ids:
        return list(by_id.values())

    targets: list[ActionTarget] = []
    for workbook_id in workbook_ids:
        if workbook_id in by_id:
            targets.append(by_id[workbook_id])
            continue

        normalized_id = str(workbook_id).strip()
        if normalized_id and _looks_like_saved_workbook_path(normalized_id):
            targets.append(
                ActionTarget(
                    workbook_id=normalized_id,
                    name=os.path.basename(normalized_id),
                    full_path=normalized_id,
                )
            )
    return targets


def _looks_like_saved_workbook_path(value: str) -> bool:
    lowered = value.lower()
    return lowered.endswith(('.xlsx', '.xlsm', '.xls', '.xlsb'))


def _action_response(results: list[dict[str, str]]) -> ApiResponse:
    return ApiResponse(
        success=True,
        data=[WorkbookActionResultData(**item).model_dump() for item in results],
        error=None,
    )


@router.post('/workbooks/actions/show', response_model=ApiResponse)
async def show_workbooks(request: Request, payload: WorkbookActionRequest) -> ApiResponse:
    targets = _select_targets(request, payload.workbook_ids)
    return _action_response(actions_service.show(targets))


@router.post('/workbooks/actions/save', response_model=ApiResponse)
async def save_workbooks(request: Request, payload: WorkbookActionRequest) -> ApiResponse:
    targets = _select_targets(request, payload.workbook_ids)
    return _action_response(actions_service.save(targets))


@router.post('/workbooks/actions/close', response_model=ApiResponse)
async def close_workbooks(request: Request, payload: WorkbookActionRequest) -> ApiResponse:
    targets = _select_targets(request, payload.workbook_ids)
    return _action_response(actions_service.close(targets))


@router.post('/workbooks/actions/arrange', response_model=ApiResponse)
async def arrange_workbooks(request: Request, payload: WorkbookActionRequest) -> ApiResponse:
    targets = _select_targets(request, payload.workbook_ids)
    return _action_response(actions_service.arrange(targets))


@router.post('/workbooks/actions/open-folder', response_model=ApiResponse)
async def open_workbook_folder(request: Request, payload: WorkbookActionRequest) -> ApiResponse:
    targets = _select_targets(request, payload.workbook_ids)
    return _action_response(actions_service.open_folder(targets))


@router.post('/workbooks/history/delete', response_model=ApiResponse)
async def delete_workbook_history(request: Request, payload: WorkbookHistoryDeleteRequest) -> ApiResponse:
    repository = request.app.state.workbook_repository
    deleted_ids = repository.delete_workbook_history_by_ids(payload.workbook_ids)
    results = [
        {
            'workbook_id': str(workbook_id),
            'status': 'success' if workbook_id in deleted_ids else 'failed',
            'message': '履歴を削除しました。' if workbook_id in deleted_ids else '対象履歴が見つかりません。',
        }
        for workbook_id in payload.workbook_ids
    ]
    return _action_response(results)
