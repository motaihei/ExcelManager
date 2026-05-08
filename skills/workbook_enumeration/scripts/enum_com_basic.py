from __future__ import annotations

import json
from datetime import datetime


def main() -> None:
    try:
        import pythoncom
        import win32com.client
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"success": False, "error": f"COM import failed: {exc}"}, ensure_ascii=False, indent=2))
        return

    pythoncom.CoInitialize()
    try:
        try:
            app = win32com.client.GetActiveObject("Excel.Application")
        except Exception:
            print(json.dumps({
                "success": True,
                "source": "com",
                "generated_at": datetime.now().isoformat(timespec="seconds"),
                "count": 0,
                "workbooks": [],
            }, ensure_ascii=False, indent=2))
            return

        items: list[dict] = []
        for workbook in list(app.Workbooks):
            try:
                full_name = str(workbook.FullName).strip() if workbook.FullName else None
                items.append({
                    "name": str(workbook.Name),
                    "full_path": full_name if full_name else None,
                    "saved": bool(workbook.Saved),
                    "read_only": bool(workbook.ReadOnly),
                })
            except Exception as exc:  # noqa: BLE001
                items.append({"error": str(exc)})

        result = {
            "success": True,
            "source": "com",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "count": len(items),
            "workbooks": items,
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
    finally:
        pythoncom.CoUninitialize()


if __name__ == "__main__":
    main()
