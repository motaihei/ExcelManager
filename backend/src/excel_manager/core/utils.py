from __future__ import annotations

from datetime import datetime, timezone, timedelta

JST = timezone(timedelta(hours=9))


def now_jst() -> datetime:
    return datetime.now(tz=JST)


def to_api_datetime(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(JST).isoformat(timespec="seconds")


def to_db_datetime(dt: datetime) -> str:
    return dt.astimezone(JST).strftime("%Y-%m-%d %H:%M:%S")


def normalize_path(path: str) -> str:
    import os

    normalized = os.path.abspath(path)
    normalized = os.path.normpath(normalized)
    normalized = normalized.rstrip("\\/")
    # Windows運用前提: スラッシュ表記ゆれを吸収して同一キーで比較する。
    normalized = normalized.replace("/", "\\")
    normalized = os.path.normcase(normalized)
    return normalized
