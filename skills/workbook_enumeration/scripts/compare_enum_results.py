from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def run_script(path: Path) -> dict:
    completed = subprocess.run(
        [sys.executable, str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    stdout = completed.stdout.strip()
    stderr = completed.stderr.strip()

    if completed.returncode != 0:
        return {
            "success": False,
            "script": path.name,
            "returncode": completed.returncode,
            "stdout": stdout,
            "stderr": stderr,
        }

    try:
        return json.loads(stdout) if stdout else {
            "success": False,
            "script": path.name,
            "error": "No stdout",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "success": False,
            "script": path.name,
            "error": f"Failed to parse JSON: {exc}",
            "stdout": stdout,
            "stderr": stderr,
        }


def normalize_com_workbook(item: dict) -> str | None:
    full_path = item.get("full_path")
    if isinstance(full_path, str) and full_path.strip():
        return full_path.strip().lower()

    name = item.get("name")
    if isinstance(name, str) and name.strip():
        return name.strip().lower()

    return None


def normalize_rot_item(item: dict) -> str | None:
    display_name = item.get("display_name")
    if isinstance(display_name, str) and display_name.strip():
        return display_name.strip().lower()
    return None


def main() -> None:
    root = Path(__file__).resolve().parent
    com_result = run_script(root / "enum_com_basic.py")
    rot_result = run_script(root / "enum_rot.py")

    if not com_result.get("success") or not rot_result.get("success"):
        result = {
            "success": False,
            "comparison": {
                "com_count": com_result.get("count", 0),
                "rot_count": rot_result.get("count", 0),
                "intersection_count": 0,
                "com_only": [],
                "rot_only": [],
                "com_unique_count": 0,
                "rot_unique_count": 0,
            },
            "com": com_result,
            "rot": rot_result,
            "error": "Enumeration failed in one or more sources.",
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    com_values = {
        value
        for value in (normalize_com_workbook(item) for item in com_result.get("workbooks", []))
        if value
    }
    rot_values = {
        value
        for value in (normalize_rot_item(item) for item in rot_result.get("items", []))
        if value
    }

    intersection = sorted(com_values & rot_values)
    com_only = sorted(com_values - rot_values)
    rot_only = sorted(rot_values - com_values)

    result = {
        "success": True,
        "comparison": {
            "com_count": com_result.get("count", 0),
            "rot_count": rot_result.get("count", 0),
            "intersection_count": len(intersection),
            "com_only": com_only,
            "rot_only": rot_only,
            "com_unique_count": len(com_values),
            "rot_unique_count": len(rot_values),
        },
        "com": com_result,
        "rot": rot_result,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
