from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime

from excel_manager.core.utils import now_jst

logger = logging.getLogger(__name__)

_EXCEL_FILE_SUFFIXES = (".xlsx", ".xlsm", ".xls", ".xlsb")
_EXCEL_CLASS_TOKENS = ("00024500", "00024505")


@dataclass
class CollectedResult:
    workbooks: list[dict]
    collected_at: datetime
    excel_running: bool = True
    had_partial_error: bool = False
    collection_error: str | None = None


class ExcelCollector:
    def __init__(self) -> None:
        self._unsaved_serial = 0

    async def collect_once(self) -> CollectedResult:
        return await asyncio.to_thread(self._collect_sync)

    def _next_unsaved_id(self) -> str:
        self._unsaved_serial += 1
        return f"unsaved-{self._unsaved_serial:03d}"

    def _next_unsaved_id_for_hwnd(self, hwnd: int, index: int) -> str:
        return f"unsaved-{hwnd}-{index:03d}"

    def _is_excel_rot_candidate(self, display_name: str) -> bool:
        lowered = display_name.lower()
        if any(lowered.endswith(suffix) for suffix in _EXCEL_FILE_SUFFIXES):
            return True
        return any(token in display_name for token in _EXCEL_CLASS_TOKENS)

    def _iter_excel_apps_from_rot(self, pythoncom, win32com_client) -> tuple[list[object], bool, str | None]:
        had_partial_error = False
        collection_error: str | None = None
        apps_by_hwnd: dict[int, object] = {}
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
                        app = obj.Application if hasattr(obj, "Application") else obj
                        app_name = str(app.Name)
                        if app_name != "Microsoft Excel":
                            continue
                        hwnd = int(app.Hwnd)
                        if hwnd not in apps_by_hwnd:
                            apps_by_hwnd[hwnd] = app
                    except Exception:
                        had_partial_error = True
                        collection_error = "One or more Excel ROT entries could not be collected."
                        logger.exception("Failed to resolve ROT moniker into Excel application")
        except Exception:
            had_partial_error = True
            collection_error = "Failed to enumerate Running Object Table entries."
            logger.exception("Failed to enumerate Running Object Table")

        return list(apps_by_hwnd.values()), had_partial_error, collection_error

    def _collect_sync(self) -> CollectedResult:
        try:
            import pythoncom
            import win32com.client
        except Exception as exc:
            raise RuntimeError(f"COM import failed: {exc}") from exc

        pythoncom.CoInitialize()
        workbooks: list[dict] = []
        had_partial_error = False
        collection_error: str | None = None
        try:
            apps, rot_partial_error, rot_error = self._iter_excel_apps_from_rot(pythoncom, win32com.client)
            had_partial_error = rot_partial_error
            collection_error = rot_error
            if not apps:
                return CollectedResult(
                    workbooks=[],
                    collected_at=now_jst(),
                    excel_running=False,
                    had_partial_error=False,
                    collection_error=None,
                )

            for app in apps:
                try:
                    hwnd = int(app.Hwnd)
                except Exception:
                    hwnd = 0
                    had_partial_error = True
                    if collection_error is None:
                        collection_error = "One or more Excel application metadata fields could not be collected."
                    logger.exception("Failed to read Excel application HWND")

                try:
                    excel_workbooks = app.Workbooks
                except Exception:
                    had_partial_error = True
                    if collection_error is None:
                        collection_error = "One or more Excel applications did not expose Workbooks."
                    logger.warning("Excel COM object does not expose Workbooks. Skipping application.")
                    continue

                for index, workbook in enumerate(list(excel_workbooks), start=1):
                    try:
                        try:
                            full_name_raw = workbook.FullName
                            full_name_text = str(full_name_raw).strip() if full_name_raw else ""
                        except Exception:
                            full_name_text = ""

                        full_path = full_name_text if full_name_text else None
                        workbooks.append(
                            {
                                "name": str(workbook.Name),
                                "full_path": full_path,
                                "saved": bool(workbook.Saved),
                                "read_only": bool(workbook.ReadOnly),
                                "temporary_id": None
                                if full_path
                                else self._next_unsaved_id_for_hwnd(hwnd, index),
                            }
                        )
                    except Exception:
                        had_partial_error = True
                        if collection_error is None:
                            collection_error = "One or more workbook entries could not be collected."
                        logger.exception("Failed to collect a workbook entry")
        finally:
            pythoncom.CoUninitialize()

        return CollectedResult(
            workbooks=workbooks,
            collected_at=now_jst(),
            excel_running=True,
            had_partial_error=had_partial_error,
            collection_error=collection_error,
        )
