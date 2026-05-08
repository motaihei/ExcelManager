from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from excel_manager.services.workbook_actions import ActionTarget, WorkbookActionsService


class _FakeWorkbook:
    def __init__(self, name: str, full_name: str) -> None:
        self.Name = name
        self.FullName = full_name
        self.activated = False
        self.saved = False
        self.closed = False
        self._owner: _FakeWorkbooks | None = None

    def Activate(self) -> None:
        self.activated = True

    def Save(self) -> None:
        self.saved = True

    def Close(self, SaveChanges: bool = False) -> None:  # noqa: N803
        self.closed = True
        if self._owner is not None:
            self._owner.remove(self)


class _FakeWorkbooks:
    def __init__(self, items: list[_FakeWorkbook]) -> None:
        self._items: list[_FakeWorkbook] = []
        for item in items:
            self.append(item)

    def __iter__(self):
        return iter(self._items)

    @property
    def Count(self) -> int:
        return len(self._items)

    def Open(self, full_path: str) -> _FakeWorkbook:
        name = full_path.split("\\")[-1]
        workbook = _FakeWorkbook(name, full_path)
        self.append(workbook)
        return workbook

    def append(self, workbook: _FakeWorkbook) -> None:
        workbook._owner = self
        self._items.append(workbook)

    def remove(self, workbook: _FakeWorkbook) -> None:
        self._items.remove(workbook)


class _FakeActiveWindow:
    def __init__(self) -> None:
        self.activated = False
        self.WindowState = 0
        self.Left = 0
        self.Top = 0

    def Activate(self) -> None:
        self.activated = True


class _FakeExcelApp:
    def __init__(self, hwnd: int = 12345, workbooks: list[_FakeWorkbook] | None = None) -> None:
        self.Workbooks = _FakeWorkbooks(workbooks if workbooks is not None else [_FakeWorkbook('A.xlsx', r'C:\tmp\A.xlsx')])
        self.ActiveWindow = _FakeActiveWindow()
        self.Visible = False
        self.DisplayAlerts = True
        self.WindowState = 0
        self.Hwnd = hwnd
        self.Name = 'Microsoft Excel'
        self.quit_called = False

    def Quit(self) -> None:
        self.quit_called = True


class _FakeWorkbookObject:
    def __init__(self, app: _FakeExcelApp) -> None:
        self.Application = app


class _FakeRawObject:
    def __init__(self, payload: object) -> None:
        self._payload = payload

    def QueryInterface(self, iid: object) -> object:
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
        moniker = self._monikers[self._index]
        self._index += 1
        return [moniker]


class _FakeRot:
    def __init__(self, monikers: list[_FakeMoniker], raw_objects: dict[str, _FakeRawObject]) -> None:
        self._monikers = monikers
        self._raw_objects = raw_objects

    def EnumRunning(self) -> _FakeEnumRunning:
        return _FakeEnumRunning(self._monikers)

    def GetObject(self, moniker: _FakeMoniker) -> _FakeRawObject:
        return self._raw_objects[moniker.key]


class WorkbookActionsServiceTests(unittest.TestCase):
    def _install_fake_modules(self, fake_modules: dict[str, object]) -> dict[str, object | None]:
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

    def test_show_brings_excel_to_foreground(self) -> None:
        app = _FakeExcelApp()
        calls: list[tuple] = []

        class _FakePythonCom:
            @staticmethod
            def CoInitialize() -> None:
                return None

            @staticmethod
            def CoUninitialize() -> None:
                return None

        class _FakeWin32ComClient:
            @staticmethod
            def GetActiveObject(name: str) -> _FakeExcelApp:
                self.assertEqual(name, 'Excel.Application')
                return app

            @staticmethod
            def DispatchEx(name: str) -> _FakeExcelApp:
                self.assertEqual(name, 'Excel.Application')
                return app

        class _FakeWin32Gui:
            @staticmethod
            def ShowWindow(hwnd: int, flag: int) -> None:
                calls.append(('ShowWindow', hwnd, flag))

            @staticmethod
            def SetWindowPos(hwnd: int, insert_after: int, x: int, y: int, cx: int, cy: int, flags: int) -> None:
                calls.append(('SetWindowPos', hwnd, insert_after, x, y, cx, cy, flags))

            @staticmethod
            def SetForegroundWindow(hwnd: int) -> None:
                calls.append(('SetForegroundWindow', hwnd, None))

        fake_win32con = SimpleNamespace(
            SW_RESTORE=9,
            HWND_TOPMOST=-1,
            HWND_NOTOPMOST=-2,
        )
        fake_modules = {
            'pythoncom': _FakePythonCom,
            'win32com': SimpleNamespace(client=_FakeWin32ComClient),
            'win32com.client': _FakeWin32ComClient,
            'win32gui': _FakeWin32Gui,
            'win32con': fake_win32con,
        }
        originals = self._install_fake_modules(fake_modules)
        try:
            service = WorkbookActionsService()
            result = service.show([ActionTarget(workbook_id=r'C:\tmp\A.xlsx', name='A.xlsx', full_path=r'C:\tmp\A.xlsx')])

            self.assertEqual(result[0]['status'], 'success')
            self.assertTrue(app.ActiveWindow.activated)
            self.assertIn(('ShowWindow', 12345, 9), calls)
            self.assertIn(('SetForegroundWindow', 12345, None), calls)
            set_window_pos_calls = [call for call in calls if call[0] == 'SetWindowPos']
            self.assertEqual(set_window_pos_calls, [])
        finally:
            self._restore_modules(originals)

    def test_arrange_brings_excel_to_foreground(self) -> None:
        app = _FakeExcelApp()
        calls: list[tuple] = []

        class _FakePythonCom:
            @staticmethod
            def CoInitialize() -> None:
                return None

            @staticmethod
            def CoUninitialize() -> None:
                return None

        class _FakeWin32ComClient:
            @staticmethod
            def GetActiveObject(name: str) -> _FakeExcelApp:
                self.assertEqual(name, 'Excel.Application')
                return app

            @staticmethod
            def DispatchEx(name: str) -> _FakeExcelApp:
                self.assertEqual(name, 'Excel.Application')
                return app

        class _FakeWin32Gui:
            @staticmethod
            def ShowWindow(hwnd: int, flag: int) -> None:
                calls.append(('ShowWindow', hwnd, flag))

            @staticmethod
            def SetWindowPos(hwnd: int, insert_after: int, x: int, y: int, cx: int, cy: int, flags: int) -> None:
                calls.append(('SetWindowPos', hwnd, insert_after, x, y, cx, cy, flags))

            @staticmethod
            def SetForegroundWindow(hwnd: int) -> None:
                calls.append(('SetForegroundWindow', hwnd, None))

        fake_win32con = SimpleNamespace(
            SW_RESTORE=9,
            HWND_TOPMOST=-1,
            HWND_NOTOPMOST=-2,
        )
        fake_modules = {
            'pythoncom': _FakePythonCom,
            'win32com': SimpleNamespace(client=_FakeWin32ComClient),
            'win32com.client': _FakeWin32ComClient,
            'win32gui': _FakeWin32Gui,
            'win32con': fake_win32con,
        }
        originals = self._install_fake_modules(fake_modules)
        try:
            service = WorkbookActionsService()
            result = service.arrange([ActionTarget(workbook_id=r'C:\tmp\A.xlsx', name='A.xlsx', full_path=r'C:\tmp\A.xlsx')])

            self.assertEqual(result[0]['status'], 'success')
            self.assertEqual(app.ActiveWindow.Left, 0)
            self.assertEqual(app.ActiveWindow.Top, 0)
            self.assertIn(('ShowWindow', 12345, 9), calls)
            self.assertIn(('SetForegroundWindow', 12345, None), calls)
            set_window_pos_calls = [call for call in calls if call[0] == 'SetWindowPos']
            self.assertEqual(set_window_pos_calls, [])
        finally:
            self._restore_modules(originals)

    def test_close_quits_owned_empty_excel(self) -> None:
        app = _FakeExcelApp()
        app.Workbooks = _FakeWorkbooks([])

        class _FakePythonCom:
            @staticmethod
            def CoInitialize() -> None:
                return None

            @staticmethod
            def CoUninitialize() -> None:
                return None

        class _FakeWin32ComClient:
            @staticmethod
            def GetActiveObject(name: str) -> _FakeExcelApp:
                self.assertEqual(name, 'Excel.Application')
                return app

            @staticmethod
            def DispatchEx(name: str) -> _FakeExcelApp:
                self.assertEqual(name, 'Excel.Application')
                return app

        fake_modules = {
            'pythoncom': _FakePythonCom,
            'win32com': SimpleNamespace(client=_FakeWin32ComClient),
            'win32com.client': _FakeWin32ComClient,
        }
        originals = self._install_fake_modules(fake_modules)
        try:
            service = WorkbookActionsService()
            service._register_owned_app_hwnd(app)
            result = service.close([])

            self.assertEqual(result, [])
            self.assertTrue(app.quit_called)
        finally:
            self._restore_modules(originals)

    def test_close_finds_workbooks_across_rot_excel_instances(self) -> None:
        book_a = _FakeWorkbook('A.xlsx', r'C:\tmp\A.xlsx')
        book_b = _FakeWorkbook('B.xlsx', r'C:\tmp\B.xlsx')
        app1 = _FakeExcelApp(hwnd=101, workbooks=[book_a])
        app2 = _FakeExcelApp(hwnd=202, workbooks=[book_b])

        class _FakePythonCom:
            IID_IDispatch = 'IID_IDispatch'

            @staticmethod
            def CoInitialize() -> None:
                return None

            @staticmethod
            def CoUninitialize() -> None:
                return None

            @staticmethod
            def CreateBindCtx(_reserved: int) -> object:
                return object()

            @staticmethod
            def GetRunningObjectTable() -> _FakeRot:
                return _FakeRot(
                    [
                        _FakeMoniker(r'C:\tmp\A.xlsx', 'a'),
                        _FakeMoniker(r'C:\tmp\B.xlsx', 'b'),
                    ],
                    {
                        'a': _FakeRawObject('dispatch-a'),
                        'b': _FakeRawObject('dispatch-b'),
                    },
                )

        class _FakeWin32ComClient:
            @staticmethod
            def Dispatch(dispatch: object) -> object:
                return {
                    'dispatch-a': _FakeWorkbookObject(app1),
                    'dispatch-b': _FakeWorkbookObject(app2),
                }[dispatch]

            @staticmethod
            def GetActiveObject(name: str) -> _FakeExcelApp:
                raise RuntimeError(name)

            @staticmethod
            def DispatchEx(name: str) -> _FakeExcelApp:
                raise RuntimeError(name)

        originals = self._install_fake_modules(
            {
                'pythoncom': _FakePythonCom,
                'win32com': SimpleNamespace(client=_FakeWin32ComClient),
                'win32com.client': _FakeWin32ComClient,
            }
        )
        try:
            service = WorkbookActionsService()
            result = service.close(
                [
                    ActionTarget(workbook_id=r'C:\tmp\A.xlsx', name='A.xlsx', full_path=r'C:\tmp\A.xlsx'),
                    ActionTarget(workbook_id=r'C:\tmp\B.xlsx', name='B.xlsx', full_path=r'C:\tmp\B.xlsx'),
                ]
            )
        finally:
            self._restore_modules(originals)

        self.assertEqual([item['status'] for item in result], ['success', 'success'])
        self.assertTrue(book_a.closed)
        self.assertTrue(book_b.closed)
        self.assertEqual(app1.Workbooks.Count, 0)
        self.assertEqual(app2.Workbooks.Count, 0)

    def test_save_and_show_find_target_in_second_rot_instance(self) -> None:
        book_a = _FakeWorkbook('A.xlsx', r'C:\tmp\A.xlsx')
        book_b = _FakeWorkbook('B.xlsx', r'C:\tmp\B.xlsx')
        app1 = _FakeExcelApp(hwnd=101, workbooks=[book_a])
        app2 = _FakeExcelApp(hwnd=202, workbooks=[book_b])

        class _FakePythonCom:
            IID_IDispatch = 'IID_IDispatch'

            @staticmethod
            def CoInitialize() -> None:
                return None

            @staticmethod
            def CoUninitialize() -> None:
                return None

            @staticmethod
            def CreateBindCtx(_reserved: int) -> object:
                return object()

            @staticmethod
            def GetRunningObjectTable() -> _FakeRot:
                return _FakeRot(
                    [
                        _FakeMoniker(r'C:\tmp\A.xlsx', 'a'),
                        _FakeMoniker(r'C:\tmp\B.xlsx', 'b'),
                    ],
                    {
                        'a': _FakeRawObject('dispatch-a'),
                        'b': _FakeRawObject('dispatch-b'),
                    },
                )

        class _FakeWin32ComClient:
            @staticmethod
            def Dispatch(dispatch: object) -> object:
                return {
                    'dispatch-a': _FakeWorkbookObject(app1),
                    'dispatch-b': _FakeWorkbookObject(app2),
                }[dispatch]

            @staticmethod
            def GetActiveObject(name: str) -> _FakeExcelApp:
                raise RuntimeError(name)

            @staticmethod
            def DispatchEx(name: str) -> _FakeExcelApp:
                raise RuntimeError(name)

        fake_win32con = SimpleNamespace(SW_RESTORE=9)

        class _FakeWin32Gui:
            @staticmethod
            def ShowWindow(hwnd: int, flag: int) -> None:
                return None

            @staticmethod
            def SetForegroundWindow(hwnd: int) -> None:
                return None

        originals = self._install_fake_modules(
            {
                'pythoncom': _FakePythonCom,
                'win32com': SimpleNamespace(client=_FakeWin32ComClient),
                'win32com.client': _FakeWin32ComClient,
                'win32gui': _FakeWin32Gui,
                'win32con': fake_win32con,
            }
        )
        try:
            service = WorkbookActionsService()
            save_result = service.save(
                [ActionTarget(workbook_id=r'C:\tmp\B.xlsx', name='B.xlsx', full_path=r'C:\tmp\B.xlsx')]
            )
            show_result = service.show(
                [ActionTarget(workbook_id=r'C:\tmp\B.xlsx', name='B.xlsx', full_path=r'C:\tmp\B.xlsx')]
            )
            arrange_result = service.arrange(
                [ActionTarget(workbook_id=r'C:\tmp\B.xlsx', name='B.xlsx', full_path=r'C:\tmp\B.xlsx')]
            )
        finally:
            self._restore_modules(originals)

        self.assertEqual(save_result[0]['status'], 'success')
        self.assertEqual(show_result[0]['status'], 'success')
        self.assertEqual(arrange_result[0]['status'], 'success')
        self.assertTrue(book_b.saved)
        self.assertTrue(book_b.activated)
        self.assertEqual(app2.ActiveWindow.Left, 0)
        self.assertFalse(book_a.saved)

    def test_unsaved_workbook_id_prefers_matching_hwnd(self) -> None:
        book_a = _FakeWorkbook('Book1', '')
        book_b = _FakeWorkbook('Book1', '')
        app1 = _FakeExcelApp(hwnd=101, workbooks=[book_a])
        app2 = _FakeExcelApp(hwnd=202, workbooks=[book_b])

        service = WorkbookActionsService()
        match = service._find_open_workbook(
            [
                SimpleNamespace(app=app1, owned_app=False),
                SimpleNamespace(app=app2, owned_app=False),
            ],
            ActionTarget(workbook_id='unsaved-202-001', name='Book1', full_path=None),
        )

        self.assertIsNotNone(match)
        self.assertIs(match.workbook, book_b)


if __name__ == '__main__':
    unittest.main()
