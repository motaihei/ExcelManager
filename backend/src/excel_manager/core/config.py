from __future__ import annotations

import json
import os
from pathlib import Path

from excel_manager.models.schemas import RuntimeSettings

DEFAULT_SETTINGS = RuntimeSettings(
    collection_interval_seconds=60,
    debug_logging=False,
    retry_count=3,
    retry_interval_seconds=1,
)


class AppConfig:
    def __init__(
        self,
        runtime_settings: RuntimeSettings,
        db_path: Path,
        log_dir: Path,
        batch_commit_size: int,
        folder_scan_concurrency: int,
        allowed_origins: list[str],
    ) -> None:
        self.runtime_settings = runtime_settings
        self.db_path = db_path
        self.log_dir = log_dir
        self.batch_commit_size = batch_commit_size
        self.folder_scan_concurrency = folder_scan_concurrency
        self.allowed_origins = allowed_origins



def _parse_simple_yaml(text: str) -> dict:
    data: dict[str, object] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if value.lower() in {"true", "false"}:
            data[key] = value.lower() == "true"
        else:
            try:
                data[key] = int(value)
            except ValueError:
                data[key] = value.strip("\"'")
    return data


def load_config(config_path: str = "config/config.yaml") -> AppConfig:
    path = Path(config_path)
    parsed: dict[str, object] = {}
    if path.exists():
        text = path.read_text(encoding="utf-8")
        parsed = _parse_simple_yaml(text)

    settings = RuntimeSettings(
        collection_interval_seconds=int(parsed.get("collection_interval_seconds", DEFAULT_SETTINGS.collection_interval_seconds)),
        debug_logging=bool(parsed.get("debug_logging", DEFAULT_SETTINGS.debug_logging)),
        retry_count=int(parsed.get("retry_count", DEFAULT_SETTINGS.retry_count)),
        retry_interval_seconds=int(parsed.get("retry_interval_seconds", DEFAULT_SETTINGS.retry_interval_seconds)),
    )
    db_path = Path(str(parsed.get("db_path", "data/excel_manager.db")))
    log_dir = Path(str(parsed.get("log_dir", "logs")))
    batch_commit_size = int(parsed.get("batch_commit_size", 100))
    folder_scan_concurrency = int(parsed.get("folder_scan_concurrency", 1))
    allowed_origins_raw = os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )
    allowed_origins = [origin.strip() for origin in allowed_origins_raw.split(",") if origin.strip()]
    return AppConfig(settings, db_path, log_dir, batch_commit_size, folder_scan_concurrency, allowed_origins)


def dump_runtime_settings(settings: RuntimeSettings) -> dict:
    return json.loads(settings.model_dump_json())
