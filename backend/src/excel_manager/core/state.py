from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime
from threading import RLock

from excel_manager.models.schemas import ErrorInfo, RuntimeSettings


@dataclass
class AppState:
    workbooks: list[dict] = field(default_factory=list)
    collected_at: datetime | None = None
    last_error: ErrorInfo | None = None
    runtime_settings: RuntimeSettings = field(default_factory=RuntimeSettings)


class StateStore:
    def __init__(self, initial_settings: RuntimeSettings) -> None:
        self._lock = RLock()
        self._state = AppState(runtime_settings=initial_settings)

    def get_snapshot(self) -> AppState:
        with self._lock:
            return deepcopy(self._state)

    def update_snapshot(self, workbooks: list[dict], collected_at: datetime) -> None:
        with self._lock:
            self._state.workbooks = deepcopy(workbooks)
            self._state.collected_at = collected_at

    def update_settings(self, settings: RuntimeSettings) -> None:
        with self._lock:
            self._state.runtime_settings = settings

    def set_last_error(self, error: ErrorInfo | None) -> None:
        with self._lock:
            self._state.last_error = error

    def get_settings(self) -> RuntimeSettings:
        with self._lock:
            return self._state.runtime_settings.model_copy(deep=True)
