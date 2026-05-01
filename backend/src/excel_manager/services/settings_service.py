from __future__ import annotations

from excel_manager.models.schemas import RuntimeSettings, RuntimeSettingsPatch


class SettingsService:
    def apply_patch(self, current: RuntimeSettings, patch: RuntimeSettingsPatch) -> RuntimeSettings:
        values = current.model_dump()
        patch_values = patch.model_dump(exclude_none=True)
        values.update(patch_values)
        return RuntimeSettings(**values)
