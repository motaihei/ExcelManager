from __future__ import annotations

import gc
import logging
import os
import re
import threading
from dataclasses import dataclass

logger = logging.getLogger(__name__)

_EXCEL_FILE_SUFFIXES = ('.xlsx', '.xlsm', '.xls', '.xlsb')
_EXCEL_CLASS_TOKENS = ('00024500', '00024505')


@dataclass
class ActionTarget:
    workbook_id: str
    name: str
    full_path: str | None


@dataclass
class _ExcelSession:
    app: object
    owned_app: bool


@dataclass
class _WorkbookMatch:
    app: object
    workbook: object


class WorkbookActionsService:
    def __init__(self, retry_count: int = 3) -> None:
        self._retry_count = max(1, retry_count)
        self._owned_excel_hwnds: set[int] = set()
        self._owned_workbook_paths: set[str] = set()
        self._ownership_lock = threading.Lock()

    def show(self, targets: list[ActionTarget]) -> list[dict[str, str]]:
        import pythoncom

        results: list[dict[str, str]] = []
        pythoncom.CoInitialize()
        try:
            sessions = self._get_excel_sessions(pythoncom, allow_create=True)
            if not sessions:
                return [_ng(target.workbook_id, 'Excelを起動できませんでした。') for target in targets]

            for session in sessions:
                session.app.Visible = True
                if session.owned_app:
                    self._register_owned_app_hwnd(session.app)

            for target in targets:
                workbook = None
                try:
                    match, opened_by_service = self._find_or_open_workbook(sessions, target)
                    if match is None:
                        raise RuntimeError('対象ブックを開けませんでした。')
                    app = match.app
                    workbook = match.workbook
                    if opened_by_service and target.full_path:
                        self._register_owned_workbook(target.full_path)

                    workbook.Activate()
                    app.WindowState = -4143  # xlNormal
                    app.Visible = True
                    app.ActiveWindow.Activate()
                    self._bring_excel_to_foreground(app)
                    results.append(_ok(target.workbook_id, '表示しました。'))
                except Exception as exc:  # noqa: BLE001
                    results.append(_ng(target.workbook_id, f'表示に失敗: {exc}'))
                finally:
                    self._release_com_refs(workbook)
        finally:
            pythoncom.CoUninitialize()
        return results

    def save(self, targets: list[ActionTarget]) -> list[dict[str, str]]:
        import pythoncom

        results: list[dict[str, str]] = []
        pythoncom.CoInitialize()
        try:
            sessions = self._get_excel_sessions(pythoncom, allow_create=False)
            if not sessions:
                return [_ng(target.workbook_id, 'Excelが起動していません。') for target in targets]
            for target in targets:
                workbook = None
                try:
                    match = self._find_open_workbook(sessions, target)
                    if match is None:
                        raise RuntimeError('Excel上で対象ブックが見つかりません。')
                    workbook = match.workbook
                    workbook.Save()
                    results.append(_ok(target.workbook_id, '保存しました。'))
                except Exception as exc:  # noqa: BLE001
                    results.append(_ng(target.workbook_id, f'保存に失敗: {exc}'))
                finally:
                    self._release_com_refs(workbook)
        finally:
            pythoncom.CoUninitialize()
        return results

    def close(self, targets: list[ActionTarget]) -> list[dict[str, str]]:
        import pythoncom

        results: list[dict[str, str]] = []
        pythoncom.CoInitialize()
        try:
            sessions = self._get_excel_sessions(pythoncom, allow_create=False)
            if not sessions:
                return [_ng(target.workbook_id, 'Excelが起動していません。') for target in targets]

            for target in targets:
                workbook = None
                try:
                    match = self._find_open_workbook(sessions, target)
                    if match is None:
                        raise RuntimeError('Excel上で対象ブックが見つかりません。')
                    workbook = match.workbook
                    path_key = self._normalize_path(target.full_path)
                    workbook.Close(SaveChanges=False)
                    if path_key:
                        self._unregister_owned_workbook(path_key)
                    results.append(_ok(target.workbook_id, '閉じました。'))
                except Exception as exc:  # noqa: BLE001
                    results.append(_ng(target.workbook_id, f'閉じる操作に失敗: {exc}'))
                finally:
                    self._release_com_refs(workbook)

            for session in sessions:
                self._quit_if_owned_and_empty(session.app)
        finally:
            pythoncom.CoUninitialize()
        return results

    def arrange(self, targets: list[ActionTarget]) -> list[dict[str, str]]:
        import pythoncom

        results: list[dict[str, str]] = []
        pythoncom.CoInitialize()
        try:
            sessions = self._get_excel_sessions(pythoncom, allow_create=True)
            if not sessions:
                return [_ng(target.workbook_id, 'Excelを起動できませんでした。') for target in targets]
            for session in sessions:
                if session.owned_app:
                    self._register_owned_app_hwnd(session.app)

            left = 0
            top = 0
            for target in targets:
                workbook = None
                try:
                    match, opened_by_service = self._find_or_open_workbook(sessions, target)
                    if match is None:
                        raise RuntimeError('対象ブックを開けませんでした。')
                    app = match.app
                    workbook = match.workbook
                    if opened_by_service and target.full_path:
                        self._register_owned_workbook(target.full_path)

                    workbook.Activate()
                    window = app.ActiveWindow
                    window.WindowState = -4143  # xlNormal
                    window.Left = left
                    window.Top = top
                    self._bring_excel_to_foreground(app)
                    left += 24
                    top += 24
                    results.append(_ok(target.workbook_id, '整列しました。'))
                except Exception as exc:  # noqa: BLE001
                    results.append(_ng(target.workbook_id, f'整列に失敗: {exc}'))
                finally:
                    self._release_com_refs(workbook)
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

    def _find_or_open_workbook(
        self, sessions: list[_ExcelSession], target: ActionTarget
    ) -> tuple[_WorkbookMatch | None, bool]:
        match = self._find_open_workbook(sessions, target)
        if match is not None:
            return match, False
        if target.full_path:
            app = sessions[0].app
            return _WorkbookMatch(app=app, workbook=app.Workbooks.Open(target.full_path)), True
        return None, False

    def _find_open_workbook(self, sessions: list[_ExcelSession], target: ActionTarget) -> _WorkbookMatch | None:
        target_hwnd = self._parse_unsaved_target_hwnd(target.workbook_id)
        candidate_sessions = sessions
        if target_hwnd is not None:
            filtered = [session for session in sessions if self._get_app_hwnd(session.app) == target_hwnd]
            if filtered:
                candidate_sessions = filtered

        for session in candidate_sessions:
            workbook = self._find_open_workbook_in_app(session.app, target)
            if workbook is not None:
                return _WorkbookMatch(app=session.app, workbook=workbook)
        return None

    def _find_open_workbook_in_app(self, app: object, target: ActionTarget) -> object | None:
        target_path = self._normalize_path(target.full_path)
        for workbook in list(app.Workbooks):
            try:
                if target_path:
                    full_name = str(workbook.FullName).strip() if workbook.FullName else ''
                    if full_name and self._normalize_path(full_name) == target_path:
                        return workbook
                else:
                    if str(workbook.Name) == target.name:
                        return workbook
            except Exception:
                continue
        return None

    def _bring_excel_to_foreground(self, app: object) -> None:
        try:
            import win32con
            import win32gui

            hwnd = int(getattr(app, 'Hwnd', 0) or 0)
            if hwnd <= 0:
                return
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(hwnd)
        except Exception:
            # 表示自体は継続し、前面化のみベストエフォートで扱う
            return

    def _get_excel_sessions(self, pythoncom: object, *, allow_create: bool) -> list[_ExcelSession]:
        import win32com.client

        sessions = self._iter_excel_sessions_from_rot(pythoncom, win32com.client)
        if sessions:
            return sessions

        fallback = self._attach_or_create_excel_session(allow_create=allow_create)
        return [fallback] if fallback is not None else []

    def _iter_excel_sessions_from_rot(self, pythoncom: object, win32com_client: object) -> list[_ExcelSession]:
        sessions_by_hwnd: dict[int, _ExcelSession] = {}
        try:
            rot = pythoncom.GetRunningObjectTable()
            enum = rot.EnumRunning()
            bind_ctx = pythoncom.CreateBindCtx(0)
            while True:
                monikers = enum.Next()
                if not monikers:
                    break
                for moniker in monikers:
                    try:
                        display_name = moniker.GetDisplayName(bind_ctx, None)
                        if not self._is_excel_rot_candidate(display_name):
                            continue
                        raw_obj = rot.GetObject(moniker)
                        dispatch = raw_obj.QueryInterface(pythoncom.IID_IDispatch)
                        obj = win32com_client.Dispatch(dispatch)
                        app = obj.Application if hasattr(obj, 'Application') else obj
                        if str(app.Name) != 'Microsoft Excel':
                            continue
                        hwnd = self._get_app_hwnd(app)
                        if hwnd > 0 and hwnd not in sessions_by_hwnd:
                            sessions_by_hwnd[hwnd] = _ExcelSession(app=app, owned_app=False)
                    except Exception:
                        logger.exception('Failed to resolve ROT moniker into Excel application for workbook action')
        except Exception:
            logger.debug('Failed to enumerate Running Object Table for workbook action', exc_info=True)
        return list(sessions_by_hwnd.values())

    def _is_excel_rot_candidate(self, display_name: str) -> bool:
        lowered = display_name.lower()
        if any(lowered.endswith(suffix) for suffix in _EXCEL_FILE_SUFFIXES):
            return True
        return any(token in display_name for token in _EXCEL_CLASS_TOKENS)

    def _attach_or_create_excel_session(self, *, allow_create: bool) -> _ExcelSession | None:
        import win32com.client

        try:
            app = win32com.client.GetActiveObject('Excel.Application')
            return _ExcelSession(app=app, owned_app=False)
        except Exception:
            if not allow_create:
                return None
            app = win32com.client.DispatchEx('Excel.Application')
            return _ExcelSession(app=app, owned_app=True)

    def _get_app_hwnd(self, app: object) -> int:
        return int(getattr(app, 'Hwnd', 0) or 0)

    def _parse_unsaved_target_hwnd(self, workbook_id: str) -> int | None:
        match = re.fullmatch(r'unsaved-(\d+)-\d+', str(workbook_id))
        if not match:
            return None
        return int(match.group(1))

    def _register_owned_app_hwnd(self, app: object) -> None:
        hwnd = self._get_app_hwnd(app)
        if hwnd <= 0:
            return
        with self._ownership_lock:
            self._owned_excel_hwnds.add(hwnd)

    def _register_owned_workbook(self, full_path: str) -> None:
        path_key = self._normalize_path(full_path)
        if not path_key:
            return
        with self._ownership_lock:
            self._owned_workbook_paths.add(path_key)

    def _unregister_owned_workbook(self, full_path: str) -> None:
        with self._ownership_lock:
            self._owned_workbook_paths.discard(full_path)

    def _quit_if_owned_and_empty(self, app: object) -> None:
        hwnd = self._get_app_hwnd(app)
        if hwnd <= 0:
            return

        with self._ownership_lock:
            is_owned_app = hwnd in self._owned_excel_hwnds
        if not is_owned_app:
            return

        try:
            workbooks = app.Workbooks
            workbook_count = int(workbooks.Count)
            self._release_com_refs(workbooks)
        except Exception:
            return

        if workbook_count != 0:
            return

        try:
            app.DisplayAlerts = False
            app.Quit()
        except Exception:
            return
        finally:
            with self._ownership_lock:
                self._owned_excel_hwnds.discard(hwnd)

    def _normalize_path(self, full_path: str | None) -> str | None:
        if not full_path:
            return None
        return os.path.normcase(os.path.normpath(str(full_path).strip()))

    def _release_com_refs(self, *objects: object | None) -> None:
        for obj in objects:
            if obj is None:
                continue
            try:
                del obj
            except Exception:
                pass
        gc.collect()


def _ok(workbook_id: str, message: str) -> dict[str, str]:
    return {'workbook_id': workbook_id, 'status': 'success', 'message': message}


def _ng(workbook_id: str, message: str) -> dict[str, str]:
    return {'workbook_id': workbook_id, 'status': 'failed', 'message': message}
