from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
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


def main() -> None:
    root = Path(__file__).resolve().parent
    dumps_dir = root.parent / "dumps"
    dumps_dir.mkdir(parents=True, exist_ok=True)

    com_result = run_script(root / "enum_com_basic.py")
    rot_result = run_script(root / "enum_rot.py")

    timestamp = datetime.now()
    payload = {
        "success": bool(com_result.get("success")) and bool(rot_result.get("success")),
        "generated_at": timestamp.isoformat(timespec="seconds"),
        "com": com_result,
        "rot": rot_result,
    }

    file_name = f"enumeration_snapshot_{timestamp.strftime('%Y%m%d_%H%M%S')}.json"
    dump_path = dumps_dir / file_name
    dump_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    output = {
        "success": payload["success"],
        "com_count": com_result.get("count", 0),
        "rot_count": rot_result.get("count", 0),
        "dump_path": str(dump_path),
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
