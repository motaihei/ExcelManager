from __future__ import annotations

import sqlite3
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from excel_manager.api import routes_workbooks
from excel_manager.core.state import StateStore
from excel_manager.core.utils import now_jst
from excel_manager.db.repositories import PersistWorkbook, WorkbookRepository
from excel_manager.db.schema import initialize_schema
from excel_manager.models.schemas import RuntimeSettings


def create_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(':memory:', check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    initialize_schema(conn)
    return conn


class WorkbookActionsApiTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.conn = create_conn()
        self.repo = WorkbookRepository(self.conn)
        self.repo.upsert_workbooks_from_scan(
            [PersistWorkbook('A.xlsx', r'C:\tmp\A.xlsx', '.xlsx', 1, '2026-05-01 00:00:00')],
            now_jst(),
        )

        state_store = StateStore(
            RuntimeSettings(
                collection_interval_seconds=60,
                debug_logging=False,
                retry_count=3,
                retry_interval_seconds=1,
            )
        )
        state_store.update_snapshot(
            [
                {
                    'name': 'A.xlsx',
                    'full_path': r'C:\tmp\A.xlsx',
                    'saved': True,
                    'read_only': False,
                    'temporary_id': None,
                }
            ],
            now_jst(),
        )

        self.request = SimpleNamespace(
            app=SimpleNamespace(state=SimpleNamespace(workbook_repository=self.repo, state_store=state_store))
        )

    def tearDown(self) -> None:
        self.conn.close()

    async def test_delete_history(self) -> None:
        response = await routes_workbooks.delete_workbook_history(
            self.request,
            routes_workbooks.WorkbookHistoryDeleteRequest(workbook_ids=[1, 999]),
        )
        self.assertTrue(response.success)
        self.assertEqual(response.data[0]['status'], 'success')
        self.assertEqual(response.data[1]['status'], 'failed')

    async def test_show_workbooks_route(self) -> None:
        class StubService:
            def show(self, targets):
                return [{'workbook_id': targets[0].workbook_id, 'status': 'success', 'message': 'ok'}]

        original = routes_workbooks.actions_service
        routes_workbooks.actions_service = StubService()
        try:
            response = await routes_workbooks.show_workbooks(
                self.request,
                routes_workbooks.WorkbookActionRequest(workbook_ids=[r'C:\tmp\A.xlsx']),
            )
            self.assertTrue(response.success)
            self.assertEqual(response.data[0]['workbook_id'], r'C:\tmp\A.xlsx')
        finally:
            routes_workbooks.actions_service = original

    async def test_show_workbooks_route_uses_history_path_when_not_in_current_state(self) -> None:
        class StubService:
            def show(self, targets):
                return [{'workbook_id': targets[0].workbook_id, 'status': 'success', 'message': targets[0].name}]

        original = routes_workbooks.actions_service
        routes_workbooks.actions_service = StubService()
        try:
            response = await routes_workbooks.show_workbooks(
                self.request,
                routes_workbooks.WorkbookActionRequest(workbook_ids=[r'C:\tmp\HistoryOnly.xlsx']),
            )
            self.assertTrue(response.success)
            self.assertEqual(response.data[0]['workbook_id'], r'C:\tmp\HistoryOnly.xlsx')
            self.assertEqual(response.data[0]['message'], 'HistoryOnly.xlsx')
        finally:
            routes_workbooks.actions_service = original


if __name__ == '__main__':
    unittest.main()
