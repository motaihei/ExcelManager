from __future__ import annotations

import json
from datetime import datetime

_EXCEL_FILE_SUFFIXES = (".xlsx", ".xlsm", ".xls", ".xlsb")
_EXCEL_CLASS_TOKENS = ("00024500", "00024505")


def _is_excel_candidate(display_name: str) -> bool:
    lowered = display_name.lower()
    if any(lowered.endswith(suffix) for suffix in _EXCEL_FILE_SUFFIXES):
        return True
    return any(token in display_name for token in _EXCEL_CLASS_TOKENS)


def main() -> None:
    try:
        import pythoncom
        import win32com.client
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"success": False, "error": f"COM import failed: {exc}"}, ensure_ascii=False, indent=2))
        return

    pythoncom.CoInitialize()
    try:
        items: list[dict] = []
        try:
            rot = pythoncom.GetRunningObjectTable()
            enum = rot.EnumRunning()
            bind_ctx = pythoncom.CreateBindCtx(0)
            while True:
                monikers = enum.Next()
                if not monikers:
                    break
                for moniker in monikers:
                    display_name = None
                    try:
                        display_name = moniker.GetDisplayName(bind_ctx, None)
                        if not _is_excel_candidate(display_name):
                            continue
                        raw_obj = rot.GetObject(moniker)
                        dispatch = raw_obj.QueryInterface(pythoncom.IID_IDispatch)
                        obj = win32com.client.Dispatch(dispatch)
                        app = obj.Application if hasattr(obj, "Application") else obj
                        app_name = str(app.Name)
                        if app_name != "Microsoft Excel":
                            continue
                        hwnd = int(app.Hwnd)
                        items.append({"display_name": display_name, "app_name": app_name, "hwnd": hwnd})
                    except Exception as exc:  # noqa: BLE001
                        items.append({"display_name": display_name, "error": str(exc)})
        except Exception as exc:  # noqa: BLE001
            print(json.dumps({"success": False, "error": f"ROT enumeration failed: {exc}"}, ensure_ascii=False, indent=2))
            return

        result = {
            "success": True,
            "source": "rot",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "count": len(items),
            "items": items,
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
    finally:
        pythoncom.CoUninitialize()


if __name__ == "__main__":
    main()
