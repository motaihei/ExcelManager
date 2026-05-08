from __future__ import annotations

import json
from datetime import datetime


def main() -> None:
    try:
        import pythoncom
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"success": False, "error": f"pythoncom import failed: {exc}"}, ensure_ascii=False, indent=2))
        return

    pythoncom.CoInitialize()
    try:
        items: list[dict] = []
        try:
            rot = pythoncom.GetRunningObjectTable()
            enum = rot.EnumRunning()
            while True:
                monikers = enum.Next()
                if not monikers:
                    break
                for moniker in monikers:
                    try:
                        ctx = pythoncom.CreateBindCtx(0)
                        display_name = moniker.GetDisplayName(ctx, None)
                        if "Excel" in display_name or "excel" in display_name:
                            items.append({"display_name": display_name})
                    except Exception as exc:  # noqa: BLE001
                        items.append({"display_name": None, "error": str(exc)})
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
