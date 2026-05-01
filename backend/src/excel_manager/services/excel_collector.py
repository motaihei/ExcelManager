from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime

from excel_manager.core.utils import now_jst

logger = logging.getLogger(__name__)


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
            try:
                app = win32com.client.GetActiveObject("Excel.Application")
            except Exception:
                return CollectedResult(
                    workbooks=[],
                    collected_at=now_jst(),
                    excel_running=False,
                    had_partial_error=False,
                    collection_error=None,
                )

            try:
                excel_workbooks = app.Workbooks
            except AttributeError:
                logger.warning("Excel COM object does not expose Workbooks. Returning partial result.")
                return CollectedResult(
                    workbooks=[],
                    collected_at=now_jst(),
                    excel_running=True,
                    had_partial_error=True,
                    collection_error="Excel COM object does not expose Workbooks.",
                )

            for workbook in list(excel_workbooks):
                try:
                    try:
                        full_name_raw = workbook.FullName
                        full_name = str(full_name_raw).strip() if full_name_raw else None
                    except Exception:
                        full_name = None
                    workbooks.append(
                        {
                            "name": str(workbook.Name),
                            "full_path": full_name if full_name else None,
                            "saved": bool(workbook.Saved),
                            "read_only": bool(workbook.ReadOnly),
                            "temporary_id": None if full_name else self._next_unsaved_id(),
                        }
                    )
                except Exception:
                    had_partial_error = True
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
