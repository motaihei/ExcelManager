from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from datetime import datetime
from threading import Event

from excel_manager.core.utils import now_jst
from excel_manager.db.repositories import FolderScanRepository, PersistWorkbook, WorkbookRepository

logger = logging.getLogger(__name__)

EXCEL_EXTENSIONS = {".xlsx", ".xlsm", ".xls", ".xlsb"}
WINDOWS_HIDDEN_ATTRIBUTE = 0x02


@dataclass
class FolderScanResult:
    found_count: int
    registered_count: int
    error_count: int
    root_failed: bool = False


class FolderScanCancelled(Exception):
    pass


class FolderScanner:
    def __init__(
        self,
        scan_repository: FolderScanRepository,
        workbook_repository: WorkbookRepository,
    ) -> None:
        self._scan_repository = scan_repository
        self._workbook_repository = workbook_repository

    def scan(
        self,
        scan_run_id: int,
        target_path: str,
        include_hidden: bool,
        retry_count: int,
        retry_interval_seconds: int,
        cancel_event: Event | None = None,
    ) -> FolderScanResult:
        found_count = 0
        error_count = 0
        root_failed = False
        workbooks: list[PersistWorkbook] = []
        stack = [target_path]
        logger.info(
            "Folder scan started: scan_run_id=%s target_path=%s include_hidden=%s",
            scan_run_id,
            target_path,
            include_hidden,
        )

        while stack:
            if cancel_event and cancel_event.is_set():
                raise FolderScanCancelled("Folder scan was cancelled.")
            folder_path = stack.pop()
            logger.info(
                "Folder scan directory started: scan_run_id=%s path=%s pending_dirs=%d",
                scan_run_id,
                folder_path,
                len(stack),
            )
            entries, error = self._read_directory(folder_path, retry_count, retry_interval_seconds)
            folder_files_seen = 0
            folder_excel_found = 0
            folder_queued_dirs = 0
            folder_errors_before = error_count
            if error:
                error_count += 1
                root_failed = folder_path == target_path
                self._record_error(scan_run_id, folder_path, error)
                logger.warning(
                    "Folder scan skipped directory: scan_run_id=%s path=%s error_type=%s error=%s",
                    scan_run_id,
                    folder_path,
                    _error_type(error),
                    error,
                )
                if root_failed:
                    break
                continue

            for entry in entries:
                if cancel_event and cancel_event.is_set():
                    raise FolderScanCancelled("Folder scan was cancelled.")
                entry_path = entry.path
                try:
                    if not include_hidden and self._is_hidden(entry):
                        logger.debug(
                            "Folder scan skipped hidden entry: scan_run_id=%s path=%s",
                            scan_run_id,
                            entry_path,
                        )
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(entry_path)
                        folder_queued_dirs += 1
                        logger.debug(
                            "Folder scan queued directory: scan_run_id=%s path=%s",
                            scan_run_id,
                            entry_path,
                        )
                        continue
                    if not entry.is_file(follow_symlinks=False):
                        logger.debug(
                            "Folder scan skipped non-file entry: scan_run_id=%s path=%s",
                            scan_run_id,
                            entry_path,
                        )
                        continue
                except OSError as exc:
                    error_count += 1
                    self._record_error(scan_run_id, entry_path, exc)
                    logger.warning(
                        "Folder scan skipped entry: scan_run_id=%s path=%s error_type=%s error=%s",
                        scan_run_id,
                        entry_path,
                        _error_type(exc),
                        exc,
                    )
                    continue

                folder_files_seen += 1
                if entry.name.startswith("~$"):
                    logger.debug(
                        "Folder scan skipped temp file: scan_run_id=%s path=%s",
                        scan_run_id,
                        entry_path,
                    )
                    continue

                extension = os.path.splitext(entry.name)[1].lower()
                if extension not in EXCEL_EXTENSIONS:
                    logger.debug(
                        "Folder scan skipped non-excel file: scan_run_id=%s path=%s extension=%s",
                        scan_run_id,
                        entry_path,
                        extension,
                    )
                    continue

                found_count += 1
                folder_excel_found += 1
                logger.debug(
                    "Folder scan found excel file: scan_run_id=%s path=%s extension=%s",
                    scan_run_id,
                    entry_path,
                    extension,
                )
                workbook, error = self._build_workbook(entry, extension, retry_count, retry_interval_seconds)
                if error:
                    error_count += 1
                    self._record_error(scan_run_id, entry_path, error)
                    logger.warning(
                        "Folder scan skipped file: scan_run_id=%s path=%s error_type=%s error=%s",
                        scan_run_id,
                        entry_path,
                        _error_type(error),
                        error,
                    )
                    continue
                if workbook:
                    workbooks.append(workbook)

                if (found_count + error_count) % 50 == 0:
                    self._scan_repository.update_counts(scan_run_id, found_count, len(workbooks), error_count)
                    logger.info(
                        "Folder scan progress: scan_run_id=%s found_count=%d registered_pending_count=%d error_count=%d",
                        scan_run_id,
                        found_count,
                        len(workbooks),
                        error_count,
                    )

            logger.info(
                "Folder scan directory completed: scan_run_id=%s path=%s files_seen=%d excel_found=%d queued_dirs=%d errors=%d",
                scan_run_id,
                folder_path,
                folder_files_seen,
                folder_excel_found,
                folder_queued_dirs,
                error_count - folder_errors_before,
            )

        registered_count = 0
        if workbooks:
            self._workbook_repository.upsert_workbooks_from_scan(workbooks, now_jst())
            registered_count = len(workbooks)

        self._scan_repository.update_counts(scan_run_id, found_count, registered_count, error_count)
        logger.info(
            "Folder scan finished: scan_run_id=%s target_path=%s found_count=%d registered_count=%d error_count=%d root_failed=%s",
            scan_run_id,
            target_path,
            found_count,
            registered_count,
            error_count,
            root_failed,
        )
        return FolderScanResult(
            found_count=found_count,
            registered_count=registered_count,
            error_count=error_count,
            root_failed=root_failed,
        )

    def _read_directory(
        self,
        folder_path: str,
        retry_count: int,
        retry_interval_seconds: int,
    ) -> tuple[list[os.DirEntry], OSError | None]:
        return self._retry(lambda: list(os.scandir(folder_path)), retry_count, retry_interval_seconds)

    def _build_workbook(
        self,
        entry: os.DirEntry,
        extension: str,
        retry_count: int,
        retry_interval_seconds: int,
    ) -> tuple[PersistWorkbook | None, OSError | None]:
        stat_result, error = self._retry(entry.stat, retry_count, retry_interval_seconds)
        if error:
            return None, error

        last_modified_at = datetime.fromtimestamp(stat_result.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        return (
            PersistWorkbook(
                name=entry.name,
                full_path=entry.path,
                extension=extension,
                file_size=stat_result.st_size,
                last_modified_at=last_modified_at,
            ),
            None,
        )

    def _retry(self, action, retry_count: int, retry_interval_seconds: int):
        last_error: OSError | None = None
        for attempt in range(max(0, retry_count) + 1):
            try:
                return action(), None
            except OSError as exc:
                last_error = exc
                if attempt < retry_count and retry_interval_seconds > 0:
                    time.sleep(retry_interval_seconds)
        return None, last_error

    def _is_hidden(self, entry: os.DirEntry) -> bool:
        if entry.name.startswith("."):
            return True
        try:
            attributes = entry.stat(follow_symlinks=False).st_file_attributes
        except AttributeError:
            return False
        return bool(attributes & WINDOWS_HIDDEN_ATTRIBUTE)

    def _record_error(self, scan_run_id: int, target_path: str, error: BaseException) -> None:
        self._scan_repository.add_scan_error(
            scan_run_id=scan_run_id,
            target_path=target_path,
            error_type=_error_type(error),
            error_message=str(error),
            occurred_at=now_jst(),
        )


def _error_type(error: BaseException) -> str:
    if isinstance(error, PermissionError):
        return "permission_denied"
    if isinstance(error, OSError):
        return "read_error"
    return "unknown"
