import { useEffect, useState } from 'react'

type HistoryPageSize = 20 | 50 | 100

type UiSettings = {
  schemaVersion: number
  uiRefreshIntervalSeconds: number
  autoRefreshEnabled: boolean
  backendCollectionIntervalSeconds: number
  historySearchDebounceMs: number
  historyDefaultPageSize: HistoryPageSize
}

const defaultSettings: UiSettings = {
  schemaVersion: 1,
  uiRefreshIntervalSeconds: 30,
  autoRefreshEnabled: true,
  backendCollectionIntervalSeconds: 10,
  historySearchDebounceMs: 300,
  historyDefaultPageSize: 50
}

function normalizePageSize(value: number): HistoryPageSize {
  if (value === 20 || value === 50 || value === 100) {
    return value
  }
  return 50
}

function normalizeSettings(raw: Partial<UiSettings>): UiSettings {
  return {
    schemaVersion: 1,
    uiRefreshIntervalSeconds: Math.max(1, Math.floor(Number(raw.uiRefreshIntervalSeconds) || 30)),
    autoRefreshEnabled: Boolean(raw.autoRefreshEnabled),
    backendCollectionIntervalSeconds: Math.max(1, Math.floor(Number(raw.backendCollectionIntervalSeconds) || 10)),
    historySearchDebounceMs: Math.max(100, Math.floor(Number(raw.historySearchDebounceMs) || 300)),
    historyDefaultPageSize: normalizePageSize(Number(raw.historyDefaultPageSize))
  }
}

export function SettingsPanel(): JSX.Element {
  const [settings, setSettings] = useState<UiSettings>(defaultSettings)
  const [savedSnapshot, setSavedSnapshot] = useState<UiSettings>(defaultSettings)
  const [isSaving, setIsSaving] = useState(false)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)
  const [statusKind, setStatusKind] = useState<'success' | 'error' | null>(null)
  const isDirty =
    settings.uiRefreshIntervalSeconds !== savedSnapshot.uiRefreshIntervalSeconds ||
    settings.backendCollectionIntervalSeconds !== savedSnapshot.backendCollectionIntervalSeconds ||
    settings.historySearchDebounceMs !== savedSnapshot.historySearchDebounceMs ||
    settings.historyDefaultPageSize !== savedSnapshot.historyDefaultPageSize
  const updateSettings = (updater: (current: UiSettings) => UiSettings): void => {
    setSettings(updater)
    setStatusMessage(null)
    setStatusKind(null)
  }

  useEffect(() => {
    void (async () => {
      try {
        const loaded = await window.appAPI.loadSettings()
        const normalized = normalizeSettings(loaded)
        setSettings(normalized)
        setSavedSnapshot(normalized)
        setStatusMessage(null)
        setStatusKind(null)
      } catch (error) {
        const message = error instanceof Error ? error.message : '設定読み込みに失敗しました。'
        setStatusMessage(message)
        setStatusKind('error')
      }
    })()
  }, [])

  return (
    <main className="panelShell">
      <header className="panelHeader">
        <div>
          <div className="appTitle">ExcelManager</div>
          <div className="screenTitle">設定</div>
        </div>
        <div className={`settingsStatusBadge ${statusKind ?? 'idle'}`}>
          {statusMessage ?? (isSaving ? '保存中...' : isDirty ? '未保存' : '保存済み')}
        </div>
      </header>

      <section className="settingsPlaceholder" aria-label="設定">
        <div className="scanSectionTitle">設定</div>

        <div className="settingsGroup">
          <div className="settingsGroupTitle">現在開いているブック</div>
          <label className="settingsField">
            <span className="settingsLabel">UI更新間隔（秒）</span>
            <input
              type="number"
              min={1}
              className="settingsInput"
              value={settings.uiRefreshIntervalSeconds}
              onChange={(event) => {
                const nextValue = Math.max(1, Number(event.currentTarget.value) || 1)
                updateSettings((current) => ({
                  ...current,
                  uiRefreshIntervalSeconds: nextValue
                }))
              }}
            />
          </label>

          <label className="settingsField">
            <span className="settingsLabel">Backend収集間隔（秒）</span>
            <input
              type="number"
              min={1}
              className="settingsInput"
              value={settings.backendCollectionIntervalSeconds}
              onChange={(event) => {
                const nextValue = Math.max(1, Number(event.currentTarget.value) || 1)
                updateSettings((current) => ({
                  ...current,
                  backendCollectionIntervalSeconds: nextValue
                }))
              }}
            />
          </label>
        </div>

        <div className="settingsGroup">
          <div className="settingsGroupTitle">履歴</div>
          <label className="settingsField">
            <span className="settingsLabel">履歴検索デバウンス（ms）</span>
            <input
              type="number"
              min={100}
              className="settingsInput"
              value={settings.historySearchDebounceMs}
              onChange={(event) => {
                const nextValue = Math.max(100, Number(event.currentTarget.value) || 100)
                updateSettings((current) => ({
                  ...current,
                  historySearchDebounceMs: nextValue
                }))
              }}
            />
          </label>

          <label className="settingsField">
            <span className="settingsLabel">履歴初期表示件数</span>
            <select
              value={settings.historyDefaultPageSize}
              className="settingsInput"
              onChange={(event) => {
                const nextPageSize = normalizePageSize(Number(event.currentTarget.value))
                updateSettings((current) => ({
                  ...current,
                  historyDefaultPageSize: nextPageSize
                }))
              }}
            >
              <option value={20}>20</option>
              <option value={50}>50</option>
              <option value={100}>100</option>
            </select>
          </label>
        </div>

        <div className="settingsActions">
          <button
            type="button"
            className="toolbarButton"
            onClick={() => {
              void (async () => {
                setIsSaving(true)
                setStatusMessage(null)
                setStatusKind(null)
                try {
                  const nextSettings = normalizeSettings(settings)
                  const saved = await window.appAPI.saveSettings(nextSettings)
                  const normalized = normalizeSettings(saved)
                  setSettings(normalized)
                  setSavedSnapshot(normalized)
                  setStatusMessage('設定を保存しました。')
                  setStatusKind('success')
                } catch (error) {
                  const message = error instanceof Error ? error.message : '設定保存に失敗しました。'
                  setStatusMessage(message)
                  setStatusKind('error')
                } finally {
                  setIsSaving(false)
                }
              })()
            }}
            disabled={isSaving}
          >
            {isSaving ? '保存中...' : '保存'}
          </button>
        </div>
      </section>
    </main>
  )
}
