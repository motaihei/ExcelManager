from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class ActionTarget:
    workbook_id: str
    name: str
    full_path: str | None


class WorkbookActionsService:
    def __init__(self, retry_count: int = 3) -> None:
        self._retry_count = max(1, retry_count)

    def show(self, targets: list[ActionTarget]) -> list[dict[str, str]]:
        import pythoncom
        import win32com.client

        results: list[dict[str, str]] = []
        pythoncom.CoInitialize()
        try:
            app = win32com.client.Dispatch('Excel.Application')
            app.Visible = True
            for target in targets:
                try:
                    workbook = self._find_or_open_workbook(app, target)
                    if workbook is None:
                        raise RuntimeError('対象ブックを開けませんでした。')
                    workbook.Activate()
                    app.WindowState = -4143  # xlNormal
                    app.Visible = True
                    app.ActiveWindow.Activate()
                    results.append(_ok(target.workbook_id, '表示しました。'))
                except Exception as exc:  # noqa: BLE001
                    results.append(_ng(target.workbook_id, f'表示に失敗: {exc}'))
        finally:
            pythoncom.CoUninitialize()
        return results

    def save(self, targets: list[ActionTarget]) -> list[dict[str, str]]:
        import pythoncom
        import win32com.client

        results: list[dict[str, str]] = []
        pythoncom.CoInitialize()
        try:
            app = win32com.client.Dispatch('Excel.Application')
            for target in targets:
                try:
                    workbook = self._find_open_workbook(app, target)
                    if workbook is None:
                        raise RuntimeError('Excel上で対象ブックが見つかりません。')
                    workbook.Save()
                    results.append(_ok(target.workbook_id, '保存しました。'))
                except Exception as exc:  # noqa: BLE001
                    results.append(_ng(target.workbook_id, f'保存に失敗: {exc}'))
        finally:
            pythoncom.CoUninitialize()
        return results

    def close(self, targets: list[ActionTarget]) -> list[dict[str, str]]:
        import pythoncom
        import win32com.client

        results: list[dict[str, str]] = []
        pythoncom.CoInitialize()
        try:
            app = win32com.client.Dispatch('Excel.Application')
            for target in targets:
                try:
                    workbook = self._find_open_workbook(app, target)
                    if workbook is None:
                        raise RuntimeError('Excel上で対象ブックが見つかりません。')
                    workbook.Close(SaveChanges=False)
                    results.append(_ok(target.workbook_id, '閉じました。'))
                except Exception as exc:  # noqa: BLE001
                    results.append(_ng(target.workbook_id, f'閉じる操作に失敗: {exc}'))
        finally:
            pythoncom.CoUninitialize()
        return results

    def arrange(self, targets: list[ActionTarget]) -> list[dict[str, str]]:
        import pythoncom
        import win32com.client

        results: list[dict[str, str]] = []
        pythoncom.CoInitialize()
        try:
            app = win32com.client.Dispatch('Excel.Application')
            left = 0
            top = 0
            for target in targets:
                try:
                    workbook = self._find_or_open_workbook(app, target)
                    if workbook is None:
                        raise RuntimeError('対象ブックを開けませんでした。')
                    workbook.Activate()
                    window = app.ActiveWindow
                    window.WindowState = -4143  # xlNormal
                    window.Left = left
                    window.Top = top
                    left += 24
                    top += 24
                    results.append(_ok(target.workbook_id, '整列しました。'))
                except Exception as exc:  # noqa: BLE001
                    results.append(_ng(target.workbook_id, f'整列に失敗: {exc}'))
        finally:
            pythoncom.CoUninitialize()
        return results

    def open_folder(self, targets: list[ActionTarget]) -> list[dict[str, str]]:
        results: list[dict[str, str]] = []
        for target in targets:
            if not target.full_path:
                results.append(_ng(target.workbook_id, '未保存ブックのためフォルダを開けません。'))
                continue
            folder = os.path.dirname(target.full_path)
            if not folder:
                results.append(_ng(target.workbook_id, 'フォルダパスを特定できません。'))
                continue
            results.append(_ok(target.workbook_id, folder))
        return results

    def _find_or_open_workbook(self, app: object, target: ActionTarget) -> object | None:
        workbook = self._find_open_workbook(app, target)
        if workbook is not None:
            return workbook
        if target.full_path:
            return app.Workbooks.Open(target.full_path)
        return None

    def _find_open_workbook(self, app: object, target: ActionTarget) -> object | None:
        for workbook in list(app.Workbooks):
            try:
                if target.full_path:
                    full_name = str(workbook.FullName).strip() if workbook.FullName else ''
                    if full_name and os.path.normcase(full_name) == os.path.normcase(target.full_path):
                        return workbook
                else:
                    if str(workbook.Name) == target.name:
                        return workbook
            except Exception:
                continue
        return None


def _ok(workbook_id: str, message: str) -> dict[str, str]:
    return {'workbook_id': workbook_id, 'status': 'success', 'message': message}


def _ng(workbook_id: str, message: str) -> dict[str, str]:
    return {'workbook_id': workbook_id, 'status': 'failed', 'message': message}
