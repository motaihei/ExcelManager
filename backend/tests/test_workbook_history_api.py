from __future__ import annotations

import sqlite3
import sys
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from excel_manager.api.routes_workbooks import get_workbook_history
from excel_manager.core.utils import now_jst
from excel_manager.db.repositories import PersistWorkbook, WorkbookRepository
from excel_manager.db.schema import initialize_schema


def create_test_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(':memory:', check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    initialize_schema(conn)
    return conn


class WorkbookHistoryApiTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.conn = create_test_connection()
        self.repo = WorkbookRepository(self.conn)
        self._seed_data()
        self.request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(workbook_repository=self.repo)))

    def tearDown(self) -> None:
        self.conn.close()

    def _seed_data(self) -> None:
        collected_at = now_jst()
        self.repo.upsert_workbooks_from_opened(
            [
                PersistWorkbook('Budget.xlsx', r'C:\data\Budget.xlsx', '.xlsx', 100, '2026-05-01 10:00:00'),
                PersistWorkbook('Report.xlsm', r'C:\data\Report.xlsm', '.xlsm', 200, '2026-05-01 11:00:00'),
            ],
            collected_at,
        )
        self.repo.upsert_workbooks_from_scan(
            [
                PersistWorkbook('ScanOnly.xls', r'C:\scan\ScanOnly.xls', '.xls', 150, '2026-05-02 09:00:00'),
                PersistWorkbook('Budget.xlsx', r'C:\data\Budget.xlsx', '.xlsx', 120, '2026-05-02 10:30:00'),
            ],
            collected_at,
        )

    async def test_history_returns_paginated_items(self) -> None:
        result = await get_workbook_history(self.request, page=1, page_size=20)
        self.assertTrue(result.success)
        self.assertEqual(result.data['page'], 1)
        self.assertGreaterEqual(result.data['total_count'], 3)
        self.assertIn('detected_source', result.data['items'][0])

    async def test_history_validates_page_size(self) -> None:
        result = await get_workbook_history(self.request, page=1, page_size=10)
        self.assertFalse(result.success)
        self.assertEqual(result.error.code, 'VALIDATION_ERROR')

    async def test_history_search_target_name(self) -> None:
        result = await get_workbook_history(self.request, page=1, page_size=20, query='Budget', search_target='name')
        self.assertTrue(result.success)
        self.assertEqual(result.data['total_count'], 1)

    async def test_history_search_target_path(self) -> None:
        result = await get_workbook_history(self.request, page=1, page_size=20, query='scan', search_target='full_path')
        self.assertTrue(result.success)
        self.assertEqual(result.data['total_count'], 1)

    async def test_history_regex_invalid(self) -> None:
        result = await get_workbook_history(self.request, page=1, page_size=20, query='[abc', regex=True)
        self.assertFalse(result.success)
        self.assertEqual(result.error.code, 'VALIDATION_ERROR')

    async def test_history_regex_dangerous(self) -> None:
        result = await get_workbook_history(self.request, page=1, page_size=20, query='(a+)+$', regex=True)
        self.assertFalse(result.success)
        self.assertEqual(result.error.code, 'VALIDATION_ERROR')

    async def test_history_case_sensitive(self) -> None:
        insensitive = await get_workbook_history(
            self.request, page=1, page_size=20, query='budget', search_target='name', case_sensitive=False
        )
        sensitive = await get_workbook_history(
            self.request, page=1, page_size=20, query='budget', search_target='name', case_sensitive=True
        )
        self.assertEqual(insensitive.data['total_count'], 1)
        self.assertEqual(sensitive.data['total_count'], 0)

    async def test_history_source_filter(self) -> None:
        opened = await get_workbook_history(self.request, page=1, page_size=20, source_filter='opened')
        scanned = await get_workbook_history(self.request, page=1, page_size=20, source_filter='scanned')
        self.assertTrue(opened.success)
        self.assertTrue(scanned.success)
        self.assertGreaterEqual(opened.data['total_count'], 2)
        self.assertGreaterEqual(scanned.data['total_count'], 2)

    async def test_history_extension_filter(self) -> None:
        result = await get_workbook_history(self.request, page=1, page_size=20, extensions='.xls')
        self.assertTrue(result.success)
        self.assertEqual(result.data['total_count'], 1)

    async def test_history_date_filter(self) -> None:
        result = await get_workbook_history(
            self.request,
            page=1,
            page_size=20,
            date_field='last_modified_at',
            date_from='2026-05-02',
            date_to='2026-05-02',
        )
        self.assertTrue(result.success)
        self.assertEqual(result.data['total_count'], 2)

    async def test_history_sort_validation(self) -> None:
        result = await get_workbook_history(self.request, page=1, page_size=20, sort_key='not_exists')
        self.assertFalse(result.success)
        self.assertEqual(result.error.code, 'VALIDATION_ERROR')

    async def test_detected_source_computation(self) -> None:
        result = await get_workbook_history(self.request, page=1, page_size=20, query='Budget', search_target='name')
        self.assertTrue(result.success)
        self.assertEqual(result.data['items'][0]['detected_source'], 'both')


if __name__ == '__main__':
    unittest.main()