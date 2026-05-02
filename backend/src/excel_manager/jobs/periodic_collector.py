from __future__ import annotations

import asyncio
import logging

from excel_manager.core.state import StateStore
from excel_manager.core.utils import now_jst, to_api_datetime
from excel_manager.db.repositories import WorkbookRepository, to_persistable_workbooks
from excel_manager.models.schemas import ErrorInfo
from excel_manager.services.excel_collector import ExcelCollector

logger = logging.getLogger(__name__)


class PeriodicCollectorJob:
    def __init__(
        self,
        state_store: StateStore,
        repository: WorkbookRepository,
        collector: ExcelCollector,
    ) -> None:
        self._state_store = state_store
        self._repository = repository
        self._collector = collector
        self._task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()

    async def start(self) -> None:
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run_loop(), name="periodic-excel-collector")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            await self._run_cycle()
            interval = self._state_store.get_settings().collection_interval_seconds
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=interval)
            except asyncio.TimeoutError:
                pass

    async def _run_cycle(self) -> None:
        settings = self._state_store.get_settings()
        last_exception: Exception | None = None
        for _ in range(settings.retry_count + 1):
            try:
                result = await self._collector.collect_once()
                # resultを得られた場合は、部分失敗を含め「今回取得できた状態」で更新する。
                # 完全失敗（collect_once例外）時はこの行に到達しないため、前回snapshotを維持する。
                self._state_store.update_snapshot(result.workbooks, result.collected_at)
                if not result.excel_running:
                    self._state_store.set_last_error(None)
                elif result.collection_error:
                    self._state_store.set_last_error(
                        ErrorInfo(
                            code="COM_ERROR",
                            message=result.collection_error,
                            occurred_at=to_api_datetime(now_jst()),
                        )
                    )
                elif result.had_partial_error:
                    self._state_store.set_last_error(
                        ErrorInfo(
                            code="COM_ERROR",
                            message="One or more workbook entries could not be collected.",
                            occurred_at=to_api_datetime(now_jst()),
                        )
                    )
                else:
                    self._state_store.set_last_error(None)

                persistables = to_persistable_workbooks(result.workbooks)
                if persistables:
                    self._repository.upsert_workbooks_from_opened(persistables, result.collected_at)
                logger.info(
                    "Collection completed: excel_running=%s workbooks=%d persisted=%d partial_error=%s",
                    result.excel_running,
                    len(result.workbooks),
                    len(persistables),
                    result.had_partial_error,
                )
                return
            except Exception as exc:
                last_exception = exc
                logger.exception("Periodic collection cycle failed")
                # COM属性の不整合など回復不能と判断できる場合は過剰リトライしない。
                if isinstance(exc, AttributeError):
                    break
                await asyncio.sleep(settings.retry_interval_seconds)

        if last_exception:
            self._state_store.set_last_error(
                ErrorInfo(
                    code="COM_ERROR",
                    message=str(last_exception),
                    occurred_at=to_api_datetime(now_jst()),
                )
            )
