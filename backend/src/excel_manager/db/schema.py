from __future__ import annotations

import sqlite3

SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS excel_workbooks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        full_path TEXT NOT NULL,
        normalized_full_path TEXT NOT NULL UNIQUE,
        extension TEXT NOT NULL,
        file_size INTEGER NULL,
        last_modified_at TEXT NULL,
        last_opened_at TEXT NULL,
        last_scanned_at TEXT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS workbook_open_states (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workbook_id INTEGER NULL,
        name TEXT,
        full_path TEXT,
        normalized_full_path TEXT UNIQUE,
        saved INTEGER,
        read_only INTEGER,
        detected_at TEXT NOT NULL,
        is_open INTEGER,
        FOREIGN KEY (workbook_id) REFERENCES excel_workbooks(id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS folder_scan_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        target_path TEXT NOT NULL,
        include_hidden INTEGER NOT NULL,
        queued_at TEXT,
        started_at TEXT,
        finished_at TEXT,
        status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'success', 'partial_success', 'failed')),
        found_count INTEGER NOT NULL DEFAULT 0,
        registered_count INTEGER NOT NULL DEFAULT 0,
        error_count INTEGER NOT NULL DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS folder_scan_errors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        scan_run_id INTEGER NOT NULL,
        target_path TEXT NOT NULL,
        error_type TEXT,
        error_message TEXT NOT NULL,
        occurred_at TEXT NOT NULL,
        FOREIGN KEY (scan_run_id) REFERENCES folder_scan_runs(id) ON DELETE CASCADE
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_excel_workbooks_normalized_full_path ON excel_workbooks(normalized_full_path)",
    "CREATE INDEX IF NOT EXISTS idx_folder_scan_runs_target_path ON folder_scan_runs(target_path)",
    "CREATE INDEX IF NOT EXISTS idx_folder_scan_runs_status ON folder_scan_runs(status)",
    "CREATE INDEX IF NOT EXISTS idx_folder_scan_runs_started_at ON folder_scan_runs(started_at)",
    "CREATE INDEX IF NOT EXISTS idx_folder_scan_errors_scan_run_id ON folder_scan_errors(scan_run_id)",
]


def initialize_schema(conn: sqlite3.Connection) -> None:
    with conn:
        for statement in SCHEMA_STATEMENTS:
            conn.execute(statement)
        _ensure_workbook_history_columns(conn)


def _ensure_workbook_history_columns(conn: sqlite3.Connection) -> None:
    existing_columns = {
        str(row["name"])
        for row in conn.execute("PRAGMA table_info(excel_workbooks)").fetchall()
    }
    if "last_opened_at" not in existing_columns:
        conn.execute("ALTER TABLE excel_workbooks ADD COLUMN last_opened_at TEXT NULL")
    if "last_scanned_at" not in existing_columns:
        conn.execute("ALTER TABLE excel_workbooks ADD COLUMN last_scanned_at TEXT NULL")
