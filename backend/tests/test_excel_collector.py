from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from excel_manager.services.excel_collector import ExcelCollector


class _FakeWorkbook:
    def __init__(self, name: str, full_name: str | None, saved: bool = True, read_only: bool = False) -> None:
        self.Name = name
        self.FullName = full_name
        self.Saved = saved
        self.ReadOnly = read_only


class _BrokenWorkbook:
    @property
    def Name(self) -> str:
        raise RuntimeError('broken workbook')

    @property
    def FullName(self) -> str:
        return ''

    @property
    def Saved(self) -> bool:
        return False

    @property
    def ReadOnly(self) -> bool:
        return False


class _FakeWorkbooks:
    def __init__(self, items: list[object]) -> None:
        self._items = list(items)

    def __iter__(self):
        return iter(self._items)


class _FakeExcelApp:
    def __init__(self, hwnd: int, workbooks: list[object]) -> None:
        self.Name = 'Microsoft Excel'
        self.Hwnd = hwnd
        self.Workbooks = _FakeWorkbooks(workbooks)


class _FakeNonExcelApp:
    def __init__(self) -> None:
        self.Name = 'Other App'
        self.Hwnd = 99999
        self.Workbooks = _FakeWorkbooks([])


class _FakeWorkbookObject:
    def __init__(self, app: object) -> None:
        self.Application = app


class _FakeRawObject:
    def __init__(self, payload: object, query_calls: list[str], tag: str) -> None:
        self._payload = payload
        self._query_calls = query_calls
        self._tag = tag

    def QueryInterface(self, iid: object) -> object:
        self._query_calls.append(f'{self._tag}:{iid}')
        return self._payload


class _FakeMoniker:
    def __init__(self, display_name: str, key: str) -> None:
        self._display_name = display_name
        self.key = key

    def GetDisplayName(self, bind_ctx: object, reserved: object) -> str:
        return self._display_name


class _FakeEnumRunning:
    def __init__(self, monikers: list[_FakeMoniker]) -> None:
        self._monikers = list(monikers)
        self._index = 0

    def Next(self):
        if self._index >= len(self._monikers):
            return []
        item = self._monikers[self._index]
        self._index += 1
        return [item]


class _FakeRot:
    def __init__(self, monikers: list[_FakeMoniker], raw_objects: dict[str, _FakeRawObject]) -> None:
        self._monikers = monikers
        self._raw_objects = raw_objects

    def EnumRunning(self) -> _FakeEnumRunning:
        return _FakeEnumRunning(self._monikers)

    def GetObject(self, moniker: _FakeMoniker) -> _FakeRawObject:
        return self._raw_objects[moniker.key]


class _FakePythonCom:
    IID_IDispatch = 'IID_IDispatch'

    def __init__(self, rot: _FakeRot) -> None:
        self._rot = rot

    @staticmethod
    def CoInitialize() -> None:
        return None

    @staticmethod
    def CoUninitialize() -> None:
        return None

    @staticmethod
    def CreateBindCtx(_reserved: int) -> object:
        return object()

    def GetRunningObjectTable(self) -> _FakeRot:
        return self._rot


class _FakeWin32ComClient:
    def __init__(self, dispatch_map: dict[object, object]) -> None:
        self._dispatch_map = dispatch_map
        self.dispatch_calls: list[object] = []

    def Dispatch(self, dispatch: object) -> object:
        self.dispatch_calls.append(dispatch)
        return self._dispatch_map[dispatch]


class ExcelCollectorTests(unittest.TestCase):
    def _install_fake_modules(self, pythoncom_obj: object, client_obj: object):
        fake_modules = {
            'pythoncom': pythoncom_obj,
            'win32com': SimpleNamespace(client=client_obj),
            'win32com.client': client_obj,
        }
        originals = {key: sys.modules.get(key) for key in fake_modules}
        for key, value in fake_modules.items():
            sys.modules[key] = value
        return originals

    def _restore_modules(self, originals: dict[str, object | None]) -> None:
        for key, original in originals.items():
            if original is None:
                sys.modules.pop(key, None)
            else:
                sys.modules[key] = original

    def test_collects_workbooks_from_multiple_excel_instances(self) -> None:
        app1 = _FakeExcelApp(101, [_FakeWorkbook('A.xlsx', r'C:\tmp\A.xlsx')])
        app2 = _FakeExcelApp(202, [_FakeWorkbook('Book1', None, saved=False)])
        query_calls: list[str] = []
        monikers = [
            _FakeMoniker('C:\\tmp\\A.xlsx', 'm1'),
            _FakeMoniker('!{00024500-0000-0000-C000-000000000046}', 'm2'),
        ]
        raw = {
            'm1': _FakeRawObject('d1', query_calls, 'm1'),
            'm2': _FakeRawObject('d2', query_calls, 'm2'),
        }
        rot = _FakeRot(monikers, raw)
        pythoncom_obj = _FakePythonCom(rot)
        client = _FakeWin32ComClient({'d1': _FakeWorkbookObject(app1), 'd2': app2})

        originals = self._install_fake_modules(pythoncom_obj, client)
        try:
            collector = ExcelCollector()
            result = collector._collect_sync()
        finally:
            self._restore_modules(originals)

        self.assertTrue(result.excel_running)
        self.assertFalse(result.had_partial_error)
        self.assertEqual(len(result.workbooks), 2)
        self.assertEqual(result.workbooks[0]['name'], 'A.xlsx')
        self.assertEqual(result.workbooks[1]['temporary_id'], 'unsaved-202-001')
        self.assertEqual(query_calls, ['m1:IID_IDispatch', 'm2:IID_IDispatch'])

    def test_deduplicates_same_hwnd_from_multiple_monikers(self) -> None:
        app = _FakeExcelApp(333, [_FakeWorkbook('A.xlsx', r'C:\\A.xlsx')])
        query_calls: list[str] = []
        monikers = [
            _FakeMoniker('C:\\A.xlsx', 'm1'),
            _FakeMoniker('!{00024505-0000-0000-C000-000000000046}', 'm2'),
        ]
        raw = {
            'm1': _FakeRawObject('d1', query_calls, 'm1'),
            'm2': _FakeRawObject('d2', query_calls, 'm2'),
        }
        rot = _FakeRot(monikers, raw)
        pythoncom_obj = _FakePythonCom(rot)
        client = _FakeWin32ComClient({'d1': app, 'd2': _FakeWorkbookObject(app)})

        originals = self._install_fake_modules(pythoncom_obj, client)
        try:
            collector = ExcelCollector()
            result = collector._collect_sync()
        finally:
            self._restore_modules(originals)

        self.assertTrue(result.excel_running)
        self.assertEqual(len(result.workbooks), 1)
        self.assertEqual(result.workbooks[0]['name'], 'A.xlsx')

    def test_partial_error_when_one_workbook_fails(self) -> None:
        app = _FakeExcelApp(404, [_FakeWorkbook('A.xlsx', r'C:\\A.xlsx'), _BrokenWorkbook()])
        monikers = [_FakeMoniker('!{00024500-0000-0000-C000-000000000046}', 'm1')]
        raw = {'m1': _FakeRawObject('d1', [], 'm1')}
        rot = _FakeRot(monikers, raw)
        pythoncom_obj = _FakePythonCom(rot)
        client = _FakeWin32ComClient({'d1': app})

        originals = self._install_fake_modules(pythoncom_obj, client)
        try:
            collector = ExcelCollector()
            result = collector._collect_sync()
        finally:
            self._restore_modules(originals)

        self.assertTrue(result.excel_running)
        self.assertTrue(result.had_partial_error)
        self.assertEqual(result.collection_error, 'One or more workbook entries could not be collected.')
        self.assertEqual(len(result.workbooks), 1)
        self.assertEqual(result.workbooks[0]['name'], 'A.xlsx')

    def test_returns_not_running_when_rot_has_no_excel_candidates(self) -> None:
        app = _FakeNonExcelApp()
        monikers = [_FakeMoniker('!{00024500-0000-0000-C000-000000000046}', 'm1')]
        raw = {'m1': _FakeRawObject('d1', [], 'm1')}
        rot = _FakeRot(monikers, raw)
        pythoncom_obj = _FakePythonCom(rot)
        client = _FakeWin32ComClient({'d1': app})

        originals = self._install_fake_modules(pythoncom_obj, client)
        try:
            collector = ExcelCollector()
            result = collector._collect_sync()
        finally:
            self._restore_modules(originals)

        self.assertFalse(result.excel_running)
        self.assertFalse(result.had_partial_error)
        self.assertIsNone(result.collection_error)
        self.assertEqual(result.workbooks, [])


if __name__ == '__main__':
    unittest.main()
