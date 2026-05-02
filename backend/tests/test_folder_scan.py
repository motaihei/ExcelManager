from __future__ import annotations

import asyncio
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from excel_manager.api.routes_folders import get_folder_scan_errors, get_folder_scan_run, post_folder_scan
from excel_manager.core.utils import now_jst
from excel_manager.db.repositories import FolderScanRepository, PersistWorkbook, WorkbookRepository
from excel_manager.db.schema import initialize_schema
from excel_manager.jobs.scan_job_manager import ScanJobManager, ScanStartResult
from excel_manager.models.schemas import RuntimeSettings
from excel_manager.services.folder_scanner import FolderScanResult, FolderScanner


def create_test_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    initialize_schema(conn)
    return conn


class FolderScanRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = create_test_connection()
        self.scan_repository = FolderScanRepository(self.conn)
        self.workbook_repository = WorkbookRepository(self.conn)

    def tearDown(self) -> None:
        self.conn.close()

    def test_scan_run_lifecycle_and_errors(self) -> None:
        record = self.scan_repository.create_scan_run("C:\\data", False, now_jst())

        self.scan_repository.mark_running(record.scan_run_id, now_jst())
        self.scan_repository.update_counts(record.scan_run_id, 2, 1, 1)
        self.scan_repository.add_scan_error(record.scan_run_id, "C:\\data\\restricted", "permission_denied", "Denied", now_jst())
        self.scan_repository.finish_scan_run(record.scan_run_id, "partial_success", 2, 1, 1, now_jst())

        updated = self.scan_repository.get_scan_run(record.scan_run_id)
        errors = self.scan_repository.list_scan_errors(record.scan_run_id)

        self.assertIsNotNone(updated)
        self.assertEqual(updated.status, "partial_success")
        self.assertEqual(updated.found_count, 2)
        self.assertEqual(updated.registered_count, 1)
        self.assertEqual(updated.error_count, 1)
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].error_type, "permission_denied")

    def test_workbook_upsert_updates_same_normalized_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Book.xlsx"
            path.write_text("first", encoding="utf-8")

            self.workbook_repository.upsert_workbooks(
                [PersistWorkbook("Book.xlsx", str(path), ".xlsx", 5, "2026-05-02 10:00:00")],
                now_jst(),
            )
            self.workbook_repository.upsert_workbooks(
                [PersistWorkbook("Renamed.xlsx", str(path), ".xlsx", 6, "2026-05-02 10:01:00")],
                now_jst(),
            )

        rows = self.conn.execute("SELECT name, file_size FROM excel_workbooks").fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "Renamed.xlsx")
        self.assertEqual(rows[0]["file_size"], 6)

    def test_scan_upsert_updates_last_scanned_at(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Scanned.xlsx"
            path.write_text("first", encoding="utf-8")
            workbook = PersistWorkbook("Scanned.xlsx", str(path), ".xlsx", 10, "2026-05-02 10:00:00")
            self.workbook_repository.upsert_workbooks_from_scan([workbook], now_jst())

        row = self.conn.execute("SELECT last_scanned_at, last_opened_at FROM excel_workbooks").fetchone()
        self.assertIsNotNone(row["last_scanned_at"])
        self.assertIsNone(row["last_opened_at"])


class FolderScannerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = create_test_connection()
        self.scan_repository = FolderScanRepository(self.conn)
        self.workbook_repository = WorkbookRepository(self.conn)
        self.scanner = FolderScanner(self.scan_repository, self.workbook_repository)

    def tearDown(self) -> None:
        self.conn.close()

    def test_scanner_filters_excel_temp_and_hidden_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "book.xlsx").write_text("excel", encoding="utf-8")
            (root / "macro.xlsm").write_text("excel", encoding="utf-8")
            (root / "notes.txt").write_text("text", encoding="utf-8")
            (root / "~$book.xlsx").write_text("temp", encoding="utf-8")
            (root / ".hidden.xlsx").write_text("hidden", encoding="utf-8")

            record = self.scan_repository.create_scan_run(str(root), False, now_jst())
            with self.assertLogs("excel_manager.services.folder_scanner", level="DEBUG") as logs:
                result = self.scanner.scan(record.scan_run_id, str(root), False, 0, 0)

        rows = self.conn.execute("SELECT name FROM excel_workbooks ORDER BY name").fetchall()
        self.assertEqual(result.found_count, 2)
        self.assertEqual(result.registered_count, 2)
        self.assertEqual(result.error_count, 0)
        self.assertEqual([row["name"] for row in rows], ["book.xlsx", "macro.xlsm"])
        joined_logs = "\n".join(logs.output)
        self.assertIn("Folder scan directory started", joined_logs)
        self.assertIn("Folder scan directory completed", joined_logs)
        self.assertIn("Folder scan found excel file", joined_logs)
        self.assertIn("Folder scan skipped temp file", joined_logs)
        self.assertIn("Folder scan skipped hidden entry", joined_logs)

    def test_scanner_can_include_hidden_dot_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".hidden.xlsx").write_text("hidden", encoding="utf-8")

            record = self.scan_repository.create_scan_run(str(root), True, now_jst())
            result = self.scanner.scan(record.scan_run_id, str(root), True, 0, 0)

        rows = self.conn.execute("SELECT name FROM excel_workbooks").fetchall()
        self.assertEqual(result.found_count, 1)
        self.assertEqual(result.registered_count, 1)
        self.assertEqual(rows[0]["name"], ".hidden.xlsx")

    def test_empty_folder_is_successful_zero_count_scan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            record = self.scan_repository.create_scan_run(tmp, False, now_jst())
            result = self.scanner.scan(record.scan_run_id, tmp, False, 0, 0)

        self.assertEqual(result.found_count, 0)
        self.assertEqual(result.registered_count, 0)
        self.assertEqual(result.error_count, 0)
        self.assertFalse(result.root_failed)

    def test_scanner_logs_progress_every_50_items(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for index in range(50):
                (root / f"book_{index:03d}.xlsx").write_text("excel", encoding="utf-8")

            record = self.scan_repository.create_scan_run(str(root), False, now_jst())
            with self.assertLogs("excel_manager.services.folder_scanner", level="INFO") as logs:
                result = self.scanner.scan(record.scan_run_id, str(root), False, 0, 0)

        self.assertEqual(result.found_count, 50)
        joined_logs = "\n".join(logs.output)
        self.assertIn("Folder scan progress", joined_logs)
        self.assertIn("scan_run_id=", joined_logs)


class ScanJobManagerLoggingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.conn = create_test_connection()
        self.scan_repository = FolderScanRepository(self.conn)

    def tearDown(self) -> None:
        self.conn.close()

    async def test_job_manager_logs_running_and_completed(self) -> None:
        record = self.scan_repository.create_scan_run("C:\\data", False, now_jst())
        scanner = SimpleNamespace(
            scan=lambda scan_run_id, target_path, include_hidden, retry_count, retry_interval_seconds, cancel_event: FolderScanResult(
                found_count=1,
                registered_count=1,
                error_count=0,
            )
        )
        state_store = SimpleNamespace(
            get_settings=lambda: RuntimeSettings(
                collection_interval_seconds=60,
                retry_count=0,
                retry_interval_seconds=0,
            )
        )
        manager = ScanJobManager(self.scan_repository, scanner, state_store, concurrency=1)

        with self.assertLogs("excel_manager.jobs.scan_job_manager", level="INFO") as logs:
            await manager._run_scan(record.scan_run_id, "C:\\data", False)

        joined_logs = "\n".join(logs.output)
        self.assertIn("Folder scan running", joined_logs)
        self.assertIn("Folder scan completed", joined_logs)
        self.assertIn("elapsed_seconds=", joined_logs)


class FolderRoutesTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.conn = create_test_connection()
        self.scan_repository = FolderScanRepository(self.conn)

    def tearDown(self) -> None:
        self.conn.close()

    async def test_post_folder_scan_rejects_empty_target_path(self) -> None:
        with self.assertLogs("excel_manager.api.routes_folders", level="WARNING") as logs:
            response = await post_folder_scan(SimpleNamespace(target_path="", include_hidden=False), SimpleNamespace())

        self.assertFalse(response.success)
        self.assertEqual(response.error.code, "VALIDATION_ERROR")
        self.assertIn("Folder scan validation failed", "\n".join(logs.output))

    async def test_post_folder_scan_rejects_missing_path(self) -> None:
        with self.assertLogs("excel_manager.api.routes_folders", level="WARNING") as logs:
            response = await post_folder_scan(
                SimpleNamespace(target_path="Z:\\path\\that\\does\\not\\exist", include_hidden=False),
                SimpleNamespace(),
            )

        self.assertFalse(response.success)
        self.assertEqual(response.error.code, "INVALID_PATH")
        self.assertIn("code=INVALID_PATH", "\n".join(logs.output))

    async def test_post_folder_scan_logs_acceptance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            record = self.scan_repository.create_scan_run(tmp, False, now_jst())
            manager = SimpleNamespace(start_or_get=lambda target_path, include_hidden: ScanStartResult(record=record, reused=False))
            state = SimpleNamespace(scan_job_manager=manager)
            request = SimpleNamespace(app=SimpleNamespace(state=state))

            with self.assertLogs("excel_manager.api.routes_folders", level="INFO") as logs:
                response = await post_folder_scan(SimpleNamespace(target_path=tmp, include_hidden=False), request)

        self.assertTrue(response.success)
        joined_logs = "\n".join(logs.output)
        self.assertIn("Folder scan accepted", joined_logs)
        self.assertIn("scan_run_id=", joined_logs)

    async def test_get_scan_run_and_errors_use_common_response(self) -> None:
        record = self.scan_repository.create_scan_run("C:\\data", False, now_jst())
        self.scan_repository.add_scan_error(record.scan_run_id, "C:\\data\\bad", "read_error", "bad", now_jst())
        manager = SimpleNamespace(get_scan_run=lambda scan_run_id: self.scan_repository.get_scan_run(scan_run_id))
        state = SimpleNamespace(scan_job_manager=manager, folder_scan_repository=self.scan_repository)
        request = SimpleNamespace(app=SimpleNamespace(state=state))

        run_response = await get_folder_scan_run(record.scan_run_id, request)
        errors_response = await get_folder_scan_errors(record.scan_run_id, request)
        missing_response = await get_folder_scan_run(999, request)

        self.assertTrue(run_response.success)
        self.assertEqual(run_response.data["scan_run_id"], record.scan_run_id)
        self.assertTrue(errors_response.success)
        self.assertEqual(len(errors_response.data["errors"]), 1)
        self.assertFalse(missing_response.success)
        self.assertEqual(missing_response.error.code, "NOT_FOUND")


if __name__ == "__main__":
    unittest.main()
