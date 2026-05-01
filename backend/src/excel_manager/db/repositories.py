from __future__ import annotations

import os
import sqlite3
from threading import Lock
from dataclasses import dataclass
from datetime import datetime

from excel_manager.core.utils import normalize_path, to_db_datetime


@dataclass
class PersistWorkbook:
    name: str
    full_path: str
    extension: str
    file_size: int | None
    last_modified_at: str | None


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
