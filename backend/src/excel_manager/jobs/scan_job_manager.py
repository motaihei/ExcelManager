from __future__ import annotations

import asyncio
import logging
import os
from dataclasses import dataclass
from time import perf_counter
from threading import Event

from excel_manager.core.state import StateStore
from excel_manager.core.utils import normalize_path, now_jst
from excel_manager.db.repositories import FolderScanRepository, FolderScanRunRecord
from excel_manager.services.folder_scanner import FolderScanCancelled, FolderScanner

logger = logging.getLogger(__name__)


@dataclass
class ScanStartResult:
    record: FolderScanRunRecord
    reused: bool


class ScanJobManager:
    def __init__(
        self,
        scan_repository: FolderScanRepository,
        scanner: FolderScanner,
        state_store: StateStore,
        concurrency: int = 1,
    ) -> None:
        self._scan_repository = scan_repository
        self._scanner = scanner
        self._state_store = state_store
        self._concurrency = max(1, int(concurrency))
        self._semaphore = asyncio.Semaphore(self._concurrency)
        self._tasks: dict[tuple[str, bool], asyncio.Task] = {}
        self._run_keys: dict[int, tuple[str, bool]] = {}
        self._task_run_ids: dict[asyncio.Task, int] = {}
        self._cancel_events: dict[int, Event] = {}

    def start_or_get(self, target_path: str, include_hidden: bool) -> ScanStartResult:
        normalized_key = normalize_path(target_path)
        key = (normalized_key, include_hidden)

        active_task = self._tasks.get(key)
        if active_task and not active_task.done():
            scan_run_id = self._task_run_ids.get(active_task)
            if scan_run_id is not None:
                active_record = self._scan_repository.get_scan_run(scan_run_id)
                if active_record:
                    logger.info(
                        "Folder scan reused: scan_run_id=%s target_path=%s include_hidden=%s status=%s",
                        active_record.scan_run_id,
                        active_record.target_path,
                        active_record.include_hidden,
                        active_record.status,
                    )
                    return ScanStartResult(record=active_record, reused=True)

        display_path = _display_path(target_path)
        record = self._scan_repository.create_scan_run(display_path, include_hidden, now_jst())
        logger.info(
            "Folder scan queued: scan_run_id=%s target_path=%s include_hidden=%s concurrency=%s",
            record.scan_run_id,
            record.target_path,
            record.include_hidden,
            self._concurrency,
        )
        task = asyncio.create_task(self._run_scan(record.scan_run_id, display_path, include_hidden), name="folder-scan")
        self._tasks[key] = task
        self._run_keys[record.scan_run_id] = key
        self._task_run_ids[task] = record.scan_run_id
        task.add_done_callback(self._forget_task)
        return ScanStartResult(record=record, reused=False)

    def get_scan_run(self, scan_run_id: int) -> FolderScanRunRecord | None:
        return self._scan_repository.get_scan_run(scan_run_id)

    async def stop(self) -> None:
        tasks = [task for task in self._tasks.values() if not task.done()]
        for cancel_event in self._cancel_events.values():
            cancel_event.set()
        for task in tasks:
            scan_run_id = self._task_run_ids.get(task)
            if scan_run_id not in self._cancel_events:
                task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _run_scan(self, scan_run_id: int, target_path: str, include_hidden: bool) -> None:
        started_monotonic = perf_counter()
        try:
            async with self._semaphore:
                cancel_event = Event()
                self._cancel_events[scan_run_id] = cancel_event
                self._scan_repository.mark_running(scan_run_id, now_jst())
                logger.info(
                    "Folder scan running: scan_run_id=%s target_path=%s include_hidden=%s concurrency=%s",
                    scan_run_id,
                    target_path,
                    include_hidden,
                    self._concurrency,
                )
                settings = self._state_store.get_settings()
                try:
                    result = await asyncio.to_thread(
                        self._scanner.scan,
                        scan_run_id,
                        target_path,
                        include_hidden,
                        settings.retry_count,
                        settings.retry_interval_seconds,
                        cancel_event,
                    )
                finally:
                    self._cancel_events.pop(scan_run_id, None)
                if result.root_failed:
                    status = "failed"
                elif result.error_count > 0:
                    status = "partial_success"
                else:
                    status = "success"
                self._scan_repository.finish_scan_run(
                    scan_run_id,
                    status,
                    result.found_count,
                    result.registered_count,
                    result.error_count,
                    now_jst(),
                )
                logger.info(
                    "Folder scan completed: scan_run_id=%s target_path=%s include_hidden=%s status=%s found=%d registered=%d errors=%d elapsed_seconds=%.3f",
                    scan_run_id,
                    target_path,
                    include_hidden,
                    status,
                    result.found_count,
                    result.registered_count,
                    result.error_count,
                    perf_counter() - started_monotonic,
                )
        except asyncio.CancelledError:
            logger.warning(
                "Folder scan cancelled: scan_run_id=%s target_path=%s include_hidden=%s",
                scan_run_id,
                target_path,
                include_hidden,
            )
            self._mark_failed(scan_run_id, target_path, "Folder scan was cancelled.")
            raise
        except FolderScanCancelled as exc:
            logger.warning(
                "Folder scan cancelled: scan_run_id=%s target_path=%s include_hidden=%s message=%s",
                scan_run_id,
                target_path,
                include_hidden,
                exc,
            )
            self._mark_failed(scan_run_id, target_path, str(exc))
        except Exception as exc:  # noqa: BLE001
            logger.exception(
                "Folder scan failed: scan_run_id=%s target_path=%s include_hidden=%s",
                scan_run_id,
                target_path,
                include_hidden,
            )
            self._mark_failed(scan_run_id, target_path, str(exc))

    def _mark_failed(self, scan_run_id: int, target_path: str, message: str) -> None:
        record = self._scan_repository.get_scan_run(scan_run_id)
        found_count = record.found_count if record else 0
        registered_count = record.registered_count if record else 0
        error_count = (record.error_count if record else 0) + 1
        try:
            self._scan_repository.add_scan_error(scan_run_id, target_path, "unknown", message, now_jst())
        except Exception:  # noqa: BLE001
            logger.exception("Folder scan failed to record error: scan_run_id=%s", scan_run_id)
        self._scan_repository.finish_scan_run(
            scan_run_id,
            "failed",
            found_count,
            registered_count,
            error_count,
            now_jst(),
        )

    def _forget_task(self, task: asyncio.Task) -> None:
        scan_run_id = self._task_run_ids.pop(task, None)
        if scan_run_id is None:
            return
        key = self._run_keys.pop(scan_run_id, None)
        if key:
            self._tasks.pop(key, None)


def _display_path(path: str) -> str:
    return os.path.normpath(os.path.abspath(path)).replace("/", "\\")
