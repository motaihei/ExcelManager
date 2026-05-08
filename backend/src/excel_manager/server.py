from __future__ import annotations

import sys
from pathlib import Path

import uvicorn

src_dir = Path(__file__).resolve().parents[1]
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))


def main() -> None:
    uvicorn.run(
        "excel_manager.main:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
    )


if __name__ == "__main__":
    main()
