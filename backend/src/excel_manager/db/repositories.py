from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from threading import Lock

from excel_manager.core.utils import JST, normalize_path, to_api_datetime, to_db_datetime


@dataclass
class PersistWorkbook:
    name: str
    full_path: str
    extension: str
    file_size: int | None
    last_modified_at: str | None


@dataclass
class FolderScanRunRecord:
    scan_run_id: int
    target_path: str
    include_hidden: bool
    queued_at: str | None
    started_at: str | None
    finished_at: str | None
    status: str
    found_count: int
    registered_count: int
    error_count: int


@dataclass
class FolderScanErrorRecord:
    target_path: str
    error_type: str | None
    error_message: str
    occurred_at: str | None


class WorkbookRepository:
    def __init__(self, conn: sqlite3.Connection, batch_commit_size: int = 100) -> None:
        self._conn = conn
        self._lock = Lock()
        self._batch_commit_size = max(1, int(batch_commit_size))

    def upsert_workbooks(self, workbooks: list[PersistWorkbook], collected_at) -> None:
        if not workbooks:
            return

        now = to_db_datetime(collected_at)
        rows: list[tuple[str, str, str, str, int | None, str | None, str, str]] = []
        for wb in workbooks:
            normalized_full_path = normalize_path(wb.full_path)
            rows.append(
                (
                    wb.name,
                    wb.full_path,
                    normalized_full_path,
                    wb.extension,
                    wb.file_size,
                    wb.last_modified_at,
                    now,
                    now,
                )
            )

        statement = """
            INSERT INTO excel_workbooks (
                name, full_path, normalized_full_path, extension, file_size, last_modified_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(normalized_full_path) DO UPDATE SET
                name=excluded.name,
                full_path=excluded.full_path,
                extension=excluded.extension,
                file_size=excluded.file_size,
                last_modified_at=excluded.last_modified_at,
                updated_at=excluded.updated_at
        """

        with self._lock:
            with self._conn:
                for start in range(0, len(rows), self._batch_commit_size):
                    chunk = rows[start : start + self._batch_commit_size]
                    self._conn.executemany(statement, chunk)


class FolderScanRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._lock = Lock()

    def create_scan_run(self, target_path: str, include_hidden: bool, queued_at: datetime) -> FolderScanRunRecord:
        with self._lock:
            with self._conn:
                cursor = self._conn.execute(
                    """
                    INSERT INTO folder_scan_runs (
                        target_path, include_hidden, queued_at, status, found_count, registered_count, error_count
                    ) VALUES (?, ?, ?, 'queued', 0, 0, 0)
                    """,
                    (target_path, int(include_hidden), to_db_datetime(queued_at)),
                )
                scan_run_id = int(cursor.lastrowid)
        record = self.get_scan_run(scan_run_id)
        if record is None:
            raise RuntimeError("Created folder scan run could not be read.")
        return record

    def get_scan_run(self, scan_run_id: int) -> FolderScanRunRecord | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT
                    id, target_path, include_hidden, queued_at, started_at, finished_at,
                    status, found_count, registered_count, error_count
                FROM folder_scan_runs
                WHERE id = ?
                """,
                (scan_run_id,),
            ).fetchone()
        return _row_to_scan_run(row) if row else None

    def mark_running(self, scan_run_id: int, started_at: datetime) -> None:
        with self._lock:
            with self._conn:
                self._conn.execute(
                    """
                    UPDATE folder_scan_runs
                    SET status = 'running', started_at = ?, finished_at = NULL
                    WHERE id = ?
                    """,
                    (to_db_datetime(started_at), scan_run_id),
                )

    def update_counts(self, scan_run_id: int, found_count: int, registered_count: int, error_count: int) -> None:
        with self._lock:
            with self._conn:
                self._conn.execute(
                    """
                    UPDATE folder_scan_runs
                    SET found_count = ?, registered_count = ?, error_count = ?
                    WHERE id = ?
                    """,
                    (found_count, registered_count, error_count, scan_run_id),
                )

    def finish_scan_run(
        self,
        scan_run_id: int,
        status: str,
        found_count: int,
        registered_count: int,
        error_count: int,
        finished_at: datetime,
    ) -> None:
        with self._lock:
            with self._conn:
                self._conn.execute(
                    """
                    UPDATE folder_scan_runs
                    SET status = ?, found_count = ?, registered_count = ?, error_count = ?, finished_at = ?
                    WHERE id = ?
                    """,
                    (status, found_count, registered_count, error_count, to_db_datetime(finished_at), scan_run_id),
                )

    def add_scan_error(
        self,
        scan_run_id: int,
        target_path: str,
        error_type: str,
        error_message: str,
        occurred_at: datetime,
    ) -> None:
        with self._lock:
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO folder_scan_errors (
                        scan_run_id, target_path, error_type, error_message, occurred_at
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (scan_run_id, target_path, error_type, error_message, to_db_datetime(occurred_at)),
                )

    def list_scan_errors(self, scan_run_id: int) -> list[FolderScanErrorRecord]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT target_path, error_type, error_message, occurred_at
                FROM folder_scan_errors
                WHERE scan_run_id = ?
                ORDER BY id ASC
                """,
                (scan_run_id,),
            ).fetchall()
        return [
            FolderScanErrorRecord(
                target_path=str(row["target_path"]),
                error_type=row["error_type"],
                error_message=str(row["error_message"]),
                occurred_at=_db_datetime_to_api(row["occurred_at"]),
            )
            for row in rows
        ]


def to_persistable_workbooks(workbooks: list[dict]) -> list[PersistWorkbook]:
    persistables: list[PersistWorkbook] = []
    for wb in workbooks:
        if not wb.get("full_path"):
            continue
        path = str(wb["full_path"])
        stat_result = None
        try:
            stat_result = os.stat(path)
        except OSError:
            pass
        persistables.append(
            PersistWorkbook(
                name=str(wb["name"]),
                full_path=path,
                extension=os.path.splitext(path)[1].lower(),
                file_size=stat_result.st_size if stat_result else None,
                last_modified_at=datetime.fromtimestamp(stat_result.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                if stat_result
                else None,
            )
        )
    return persistables


def _row_to_scan_run(row: sqlite3.Row) -> FolderScanRunRecord:
    return FolderScanRunRecord(
        scan_run_id=int(row["id"]),
        target_path=str(row["target_path"]),
        include_hidden=bool(row["include_hidden"]),
        queued_at=_db_datetime_to_api(row["queued_at"]),
        started_at=_db_datetime_to_api(row["started_at"]),
        finished_at=_db_datetime_to_api(row["finished_at"]),
        status=str(row["status"]),
        found_count=int(row["found_count"]),
        registered_count=int(row["registered_count"]),
        error_count=int(row["error_count"]),
    )


def _db_datetime_to_api(value: str | None) -> str | None:
    if not value:
        return None
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return value
    return to_api_datetime(parsed.replace(tzinfo=JST))
