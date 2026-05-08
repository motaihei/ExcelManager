from __future__ import annotations

import os
import re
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


@dataclass
class WorkbookHistoryItem:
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
    detected_source: str


@dataclass
class WorkbookHistoryListResult:
    items: list[WorkbookHistoryItem]
    page: int
    page_size: int
    total_count: int
    total_pages: int
    has_previous: bool
    has_next: bool


class WorkbookRepository:
    def __init__(self, conn: sqlite3.Connection, batch_commit_size: int = 100) -> None:
        self._conn = conn
        self._lock = Lock()
        self._batch_commit_size = max(1, int(batch_commit_size))

    def upsert_workbooks(self, workbooks: list[PersistWorkbook], collected_at: datetime) -> None:
        self.upsert_workbooks_from_opened(workbooks, collected_at)

    def upsert_workbooks_from_opened(self, workbooks: list[PersistWorkbook], collected_at: datetime) -> None:
        self._upsert_workbooks(workbooks, collected_at, source='opened')

    def upsert_workbooks_from_scan(self, workbooks: list[PersistWorkbook], collected_at: datetime) -> None:
        self._upsert_workbooks(workbooks, collected_at, source='scanned')

    def _upsert_workbooks(self, workbooks: list[PersistWorkbook], collected_at: datetime, source: str) -> None:
        if not workbooks:
            return

        now = to_db_datetime(collected_at)
        rows: list[tuple[str, str, str, str, int | None, str | None, str, str, str | None, str | None]] = []
        for wb in workbooks:
            normalized_full_path = normalize_path(wb.full_path)
            last_opened_at = now if source == 'opened' else None
            last_scanned_at = now if source == 'scanned' else None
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
                    last_opened_at,
                    last_scanned_at,
                )
            )

        statement = """
            INSERT INTO excel_workbooks (
                name, full_path, normalized_full_path, extension, file_size, last_modified_at,
                created_at, updated_at, last_opened_at, last_scanned_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(normalized_full_path) DO UPDATE SET
                name=excluded.name,
                full_path=excluded.full_path,
                extension=excluded.extension,
                file_size=excluded.file_size,
                last_modified_at=excluded.last_modified_at,
                updated_at=excluded.updated_at,
                last_opened_at=CASE
                    WHEN excluded.last_opened_at IS NULL THEN excel_workbooks.last_opened_at
                    ELSE excluded.last_opened_at
                END,
                last_scanned_at=CASE
                    WHEN excluded.last_scanned_at IS NULL THEN excel_workbooks.last_scanned_at
                    ELSE excluded.last_scanned_at
                END
        """

        with self._lock:
            with self._conn:
                for start in range(0, len(rows), self._batch_commit_size):
                    chunk = rows[start : start + self._batch_commit_size]
                    self._conn.executemany(statement, chunk)

    def list_workbook_history(
        self,
        *,
        page: int,
        page_size: int,
        query: str,
        search_target: str,
        regex: bool,
        case_sensitive: bool,
        source_filter: str,
        extensions: list[str],
        date_from: str | None,
        date_to: str | None,
        date_field: str,
        sort_key: str,
        sort_direction: str,
        regex_compiled: re.Pattern[str] | None = None,
    ) -> WorkbookHistoryListResult:
        sort_column = sort_key
        sort_order = 'ASC' if sort_direction == 'asc' else 'DESC'
        offset = (page - 1) * page_size

        where_clauses: list[str] = []
        params: list[object] = []

        if source_filter == 'opened':
            where_clauses.append('last_opened_at IS NOT NULL')
        elif source_filter == 'scanned':
            where_clauses.append('last_scanned_at IS NOT NULL')

        if extensions:
            placeholders = ', '.join('?' for _ in extensions)
            where_clauses.append(f'extension IN ({placeholders})')
            params.extend(extensions)

        if date_from:
            where_clauses.append(f'{date_field} >= ?')
            params.append(f'{date_from} 00:00:00')
        if date_to:
            where_clauses.append(f'{date_field} <= ?')
            params.append(f'{date_to} 23:59:59')

        search_clause = self._build_search_clause(query, search_target, case_sensitive)
        if search_clause:
            where_clauses.append(search_clause[0])
            params.extend(search_clause[1])

        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ''

        with self._lock:
            if regex and regex_compiled:
                candidate_sql = f"""
                    SELECT
                        id, name, full_path, extension, file_size, last_modified_at, created_at, updated_at,
                        last_opened_at, last_scanned_at
                    FROM excel_workbooks
                    {where_sql}
                    ORDER BY {sort_column} {sort_order}, id ASC
                """
                rows = self._conn.execute(candidate_sql, params).fetchall()
                filtered_rows = [
                    row
                    for row in rows
                    if self._matches_regex(
                        row=row,
                        regex=regex_compiled,
                        query_target=search_target,
                        case_sensitive=case_sensitive,
                    )
                ]
                total_count = len(filtered_rows)
                page_rows = filtered_rows[offset : offset + page_size]
            else:
                count_sql = f"SELECT COUNT(1) AS cnt FROM excel_workbooks {where_sql}"
                count_row = self._conn.execute(count_sql, params).fetchone()
                total_count = int(count_row['cnt']) if count_row else 0

                query_sql = f"""
                    SELECT
                        id, name, full_path, extension, file_size, last_modified_at, created_at, updated_at,
                        last_opened_at, last_scanned_at
                    FROM excel_workbooks
                    {where_sql}
                    ORDER BY {sort_column} {sort_order}, id ASC
                    LIMIT ? OFFSET ?
                """
                page_rows = self._conn.execute(query_sql, [*params, page_size, offset]).fetchall()

        total_pages = (total_count + page_size - 1) // page_size if total_count > 0 else 0
        items = [self._row_to_history_item(row) for row in page_rows]
        return WorkbookHistoryListResult(
            items=items,
            page=page,
            page_size=page_size,
            total_count=total_count,
            total_pages=total_pages,
            has_previous=page > 1,
            has_next=page < total_pages,
        )

    def _build_search_clause(self, query: str, search_target: str, case_sensitive: bool) -> tuple[str, list[object]] | None:
        if not query:
            return None

        search_value = f'%{query}%'
        if case_sensitive:
            if search_target == 'name':
                return ('instr(name, ?) > 0', [query])
            if search_target == 'full_path':
                return ('instr(full_path, ?) > 0', [query])
            return ('(instr(name, ?) > 0 OR instr(full_path, ?) > 0)', [query, query])

        lowered = f'%{query.lower()}%'
        if search_target == 'name':
            return ('LOWER(name) LIKE ?', [lowered])
        if search_target == 'full_path':
            return ('LOWER(full_path) LIKE ?', [lowered])
        return ('(LOWER(name) LIKE ? OR LOWER(full_path) LIKE ?)', [lowered, lowered])

    def _matches_regex(
        self,
        *,
        row: sqlite3.Row,
        regex: re.Pattern[str],
        query_target: str,
        case_sensitive: bool,
    ) -> bool:
        targets: list[str] = []
        if query_target in ('name', 'both'):
            targets.append(str(row['name'] or ''))
        if query_target in ('full_path', 'both'):
            targets.append(str(row['full_path'] or ''))

        if not case_sensitive:
            targets = [value.lower() for value in targets]

        return any(regex.search(value) is not None for value in targets)

    def _row_to_history_item(self, row: sqlite3.Row) -> WorkbookHistoryItem:
        last_opened_at = _db_datetime_to_api(row['last_opened_at'])
        last_scanned_at = _db_datetime_to_api(row['last_scanned_at'])
        if last_opened_at and last_scanned_at:
            detected_source = 'both'
        elif last_opened_at:
            detected_source = 'opened'
        elif last_scanned_at:
            detected_source = 'scanned'
        else:
            detected_source = 'unknown'

        return WorkbookHistoryItem(
            id=int(row['id']),
            name=str(row['name']),
            full_path=str(row['full_path']),
            extension=str(row['extension']),
            file_size=int(row['file_size']) if row['file_size'] is not None else None,
            last_modified_at=_db_datetime_to_api(row['last_modified_at']),
            created_at=_db_datetime_to_api(row['created_at']) or str(row['created_at']),
            updated_at=_db_datetime_to_api(row['updated_at']) or str(row['updated_at']),
            last_opened_at=last_opened_at,
            last_scanned_at=last_scanned_at,
            detected_source=detected_source,
        )

    def delete_workbook_history_by_ids(self, workbook_ids: list[int]) -> set[int]:
        if not workbook_ids:
            return set()
        placeholders = ', '.join('?' for _ in workbook_ids)
        with self._lock:
            existing_rows = self._conn.execute(
                f"SELECT id FROM excel_workbooks WHERE id IN ({placeholders})",
                workbook_ids,
            ).fetchall()
            existing_ids = {int(row['id']) for row in existing_rows}
            with self._conn:
                self._conn.execute(
                    f"DELETE FROM excel_workbooks WHERE id IN ({placeholders})",
                    workbook_ids,
                )
            return existing_ids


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
            raise RuntimeError('Created folder scan run could not be read.')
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
                target_path=str(row['target_path']),
                error_type=row['error_type'],
                error_message=str(row['error_message']),
                occurred_at=_db_datetime_to_api(row['occurred_at']),
            )
            for row in rows
        ]


def to_persistable_workbooks(workbooks: list[dict]) -> list[PersistWorkbook]:
    persistables: list[PersistWorkbook] = []
    for wb in workbooks:
        if not wb.get('full_path'):
            continue
        path = str(wb['full_path'])
        stat_result = None
        try:
            stat_result = os.stat(path)
        except OSError:
            pass
        persistables.append(
            PersistWorkbook(
                name=str(wb['name']),
                full_path=path,
                extension=os.path.splitext(path)[1].lower(),
                file_size=stat_result.st_size if stat_result else None,
                last_modified_at=datetime.fromtimestamp(stat_result.st_mtime).strftime('%Y-%m-%d %H:%M:%S')
                if stat_result
                else None,
            )
        )
    return persistables


def _row_to_scan_run(row: sqlite3.Row) -> FolderScanRunRecord:
    return FolderScanRunRecord(
        scan_run_id=int(row['id']),
        target_path=str(row['target_path']),
        include_hidden=bool(row['include_hidden']),
        queued_at=_db_datetime_to_api(row['queued_at']),
        started_at=_db_datetime_to_api(row['started_at']),
        finished_at=_db_datetime_to_api(row['finished_at']),
        status=str(row['status']),
        found_count=int(row['found_count']),
        registered_count=int(row['registered_count']),
        error_count=int(row['error_count']),
    )


def _db_datetime_to_api(value: str | None) -> str | None:
    if not value:
        return None
    try:
        parsed = datetime.strptime(value, '%Y-%m-%d %H:%M:%S')
    except ValueError:
        return value
    return to_api_datetime(parsed.replace(tzinfo=JST))
