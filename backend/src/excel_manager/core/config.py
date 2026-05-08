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

APP_DATA_ROOT_ENV = "EXCEL_MANAGER_APP_DATA_DIR"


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


def _resolve_runtime_path(value: str, app_data_root: Path | None) -> Path:
    path = Path(value)
    if path.is_absolute() or app_data_root is None:
        return path
    return app_data_root / path


def load_config(config_path: str = "config/config.yaml") -> AppConfig:
    app_data_root_raw = os.getenv(APP_DATA_ROOT_ENV)
    app_data_root = Path(app_data_root_raw) if app_data_root_raw else None

    path = _resolve_runtime_path(config_path, app_data_root)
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
    db_path = _resolve_runtime_path(str(parsed.get("db_path", "data/excel_manager.db")), app_data_root)
    log_dir = _resolve_runtime_path(str(parsed.get("log_dir", "logs")), app_data_root)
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
