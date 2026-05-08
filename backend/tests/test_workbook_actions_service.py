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

    def Activate(self) -> None:
        self.activated = True


class _FakeWorkbooks:
    def __init__(self, items: list[_FakeWorkbook]) -> None:
        self._items = list(items)

    def __iter__(self):
        return iter(self._items)

    @property
    def Count(self) -> int:
        return len(self._items)

    def Open(self, full_path: str) -> _FakeWorkbook:
        name = full_path.split("\\")[-1]
        workbook = _FakeWorkbook(name, full_path)
        self._items.append(workbook)
        return workbook


class _FakeActiveWindow:
    def __init__(self) -> None:
        self.activated = False
        self.WindowState = 0
        self.Left = 0
        self.Top = 0

    def Activate(self) -> None:
        self.activated = True


class _FakeExcelApp:
    def __init__(self) -> None:
        self.Workbooks = _FakeWorkbooks([_FakeWorkbook('A.xlsx', r'C:\tmp\A.xlsx')])
        self.ActiveWindow = _FakeActiveWindow()
        self.Visible = False
        self.DisplayAlerts = True
        self.WindowState = 0
        self.Hwnd = 12345
        self.quit_called = False

    def Quit(self) -> None:
        self.quit_called = True


class WorkbookActionsServiceTests(unittest.TestCase):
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
        originals = {key: sys.modules.get(key) for key in fake_modules}
        try:
            for key, value in fake_modules.items():
                sys.modules[key] = value

            service = WorkbookActionsService()
            result = service.show([ActionTarget(workbook_id=r'C:\tmp\A.xlsx', name='A.xlsx', full_path=r'C:\tmp\A.xlsx')])

            self.assertEqual(result[0]['status'], 'success')
            self.assertTrue(app.ActiveWindow.activated)
            self.assertIn(('ShowWindow', 12345, 9), calls)
            self.assertIn(('SetForegroundWindow', 12345, None), calls)
            set_window_pos_calls = [call for call in calls if call[0] == 'SetWindowPos']
            self.assertEqual(set_window_pos_calls, [])
        finally:
            for key, original in originals.items():
                if original is None:
                    sys.modules.pop(key, None)
                else:
                    sys.modules[key] = original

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
        originals = {key: sys.modules.get(key) for key in fake_modules}
        try:
            for key, value in fake_modules.items():
                sys.modules[key] = value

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
            for key, original in originals.items():
                if original is None:
                    sys.modules.pop(key, None)
                else:
                    sys.modules[key] = original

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
        originals = {key: sys.modules.get(key) for key in fake_modules}
        try:
            for key, value in fake_modules.items():
                sys.modules[key] = value

            service = WorkbookActionsService()
            service._register_owned_app_hwnd(app)
            result = service.close([])

            self.assertEqual(result, [])
            self.assertTrue(app.quit_called)
        finally:
            for key, original in originals.items():
                if original is None:
                    sys.modules.pop(key, None)
                else:
                    sys.modules[key] = original


if __name__ == '__main__':
    unittest.main()
