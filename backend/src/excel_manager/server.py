from __future__ import annotations

import ctypes
import os
import sys
import threading
from pathlib import Path

import uvicorn

PARENT_PID_ENV = "EXCEL_MANAGER_PARENT_PID"
SYNCHRONIZE = 0x00100000
WAIT_OBJECT_0 = 0x00000000
WAIT_FAILED = 0xFFFFFFFF
INFINITE = 0xFFFFFFFF

src_dir = Path(__file__).resolve().parents[1]
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))


def _wait_for_windows_parent_exit(parent_pid: int) -> None:
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(SYNCHRONIZE, False, parent_pid)
    if not handle:
        os._exit(0)

    try:
        result = kernel32.WaitForSingleObject(handle, INFINITE)
        if result == WAIT_OBJECT_0:
            os._exit(0)
        if result == WAIT_FAILED:
            os._exit(1)
    finally:
        kernel32.CloseHandle(handle)


def start_parent_watchdog() -> None:
    parent_pid_raw = os.getenv(PARENT_PID_ENV)
    if not parent_pid_raw:
        return

    try:
        parent_pid = int(parent_pid_raw)
    except ValueError:
        return

    if parent_pid <= 0 or os.name != "nt":
        return

    thread = threading.Thread(
        target=_wait_for_windows_parent_exit,
        args=(parent_pid,),
        name="excel-manager-parent-watchdog",
        daemon=True,
    )
    thread.start()


def main() -> None:
    start_parent_watchdog()
    uvicorn.run(
        "excel_manager.main:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
    )


if __name__ == "__main__":
    main()
