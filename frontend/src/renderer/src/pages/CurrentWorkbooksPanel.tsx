import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ExcelBookTable } from '../components/ExcelBookTable'
import { LogPanel } from '../components/LogPanel'
import { MessagePanel } from '../components/MessagePanel'
import { fetchCurrentWorkbooks } from '../services/excelBookService'
import type { ApiError, ApiStatus, ExcelBook, FetchStatus, UiLogEntry, UiLogLevel } from '../types/excelBook'

const maxLogCount = 100
const defaultUiRefreshIntervalSeconds = 30

type UiSettings = {
  schemaVersion: number
  uiRefreshIntervalSeconds: number
  autoRefreshEnabled: boolean
  backendCollectionIntervalSeconds: number
  historySearchDebounceMs: number
  historyDefaultPageSize: 20 | 50 | 100
}

function areBooksShallowEqual(prev: ExcelBook[], next: ExcelBook[]): boolean {
  if (prev === next) {
    return true
  }
  if (prev.length !== next.length) {
    return false
  }
  for (let index = 0; index < prev.length; index += 1) {
    const a = prev[index]
    const b = next[index]
    if (
      a.id !== b.id ||
      a.name !== b.name ||
      a.fullPath !== b.fullPath ||
      a.saved !== b.saved ||
      a.readOnly !== b.readOnly ||
      a.temporaryId !== b.temporaryId
    ) {
      return false
    }
  }
  return true
}

function formatDateTime(value: string | null): string {
  if (!value) {
    return '未収集'
  }

  return new Date(value).toLocaleString('ja-JP', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  })
}

function getApiStatusLabel(apiStatus: ApiStatus): string {
  if (apiStatus === 'connected') {
    return 'API接続中'
  }

  if (apiStatus === 'disconnected') {
    return 'API未接続'
  }

  return '接続確認中'
}

function getStatusMessage(
  apiStatus: ApiStatus,
  fetchStatus: FetchStatus,
  collectedAt: string | null,
  books: ExcelBook[],
  errorMessage: string | null,
  lastError: ApiError | null
): string {
  if (apiStatus === 'disconnected') {
    return errorMessage ?? 'API に接続できません。FastAPI が起動しているか確認してください。'
  }

  if (fetchStatus === 'loading') {
    return '一覧を取得しています。'
  }

  if (lastError) {
    return `直近収集エラー: ${lastError.message}`
  }

  if (fetchStatus === 'success' && !collectedAt) {
    return 'まだ収集が完了していません。'
  }

  if (fetchStatus === 'success' && books.length === 0) {
    return '現在開いている Excel ブックはありません。'
  }

  if (fetchStatus === 'success') {
    return `${books.length} 件のブックを表示しています。`
  }

  return '初期化中です。'
}

export function CurrentWorkbooksPanel(): JSX.Element {
  const [books, setBooks] = useState<ExcelBook[]>([])
  const [fetchStatus, setFetchStatus] = useState<FetchStatus>('idle')
  const [apiStatus, setApiStatus] = useState<ApiStatus>('checking')
  const [collectedAt, setCollectedAt] = useState<string | null>(null)
  const [collectionIntervalSeconds, setCollectionIntervalSeconds] = useState(0)
  const [lastError, setLastError] = useState<ApiError | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [checkedIds, setCheckedIds] = useState<string[]>([])
  const [autoRefreshEnabled, setAutoRefreshEnabled] = useState(true)
  const [isFetching, setIsFetching] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [logs, setLogs] = useState<UiLogEntry[]>([])
  const [isLogExpanded, setIsLogExpanded] = useState(false)
  const [isSettingsModalOpen, setIsSettingsModalOpen] = useState(false)
  const [uiRefreshIntervalSeconds, setUiRefreshIntervalSeconds] = useState(defaultUiRefreshIntervalSeconds)
  const [backendCollectionIntervalSeconds, setBackendCollectionIntervalSeconds] = useState(10)
  const [draftUiRefreshIntervalSeconds, setDraftUiRefreshIntervalSeconds] = useState(defaultUiRefreshIntervalSeconds)
  const [draftAutoRefreshEnabled, setDraftAutoRefreshEnabled] = useState(true)
  const [draftBackendCollectionIntervalSeconds, setDraftBackendCollectionIntervalSeconds] = useState(10)
  const [historySearchDebounceMs, setHistorySearchDebounceMs] = useState(300)
  const [historyDefaultPageSize, setHistoryDefaultPageSize] = useState<20 | 50 | 100>(50)
  const [topRegionHeight, setTopRegionHeight] = useState(240)
  const [messageHeight, setMessageHeight] = useState(56)
  const [activeDivider, setActiveDivider] = useState<'top-bottom' | 'message-table' | null>(null)
  const isFetchingRef = useRef(false)
  const splitPaneRef = useRef<HTMLDivElement | null>(null)
  const upperPaneRef = useRef<HTMLDivElement | null>(null)
  const hasWarnedMissingIpcLogRef = useRef(false)

  const minTopRegionHeight = 180
  const minBottomPaneHeight = useMemo(() => (isLogExpanded ? 40 : 24), [isLogExpanded])
  const minMessageHeight = 48
  const minTableHeight = 84
  const dividerHeight = 8

  const addLog = useCallback((level: UiLogLevel, message: string): void => {
    const occurredAt = new Date().toISOString()
    const eventType = level === 'error' || level === 'warning' ? 'API' : 'SYSTEM'
    setLogs((current) => [
      {
        id: `${Date.now()}-${Math.random().toString(36).slice(2)}`,
        occurredAt,
        level,
        eventType,
        message
      },
      ...current
    ].slice(0, maxLogCount))

    const appApi = (window as Window & { appAPI?: Window['appAPI'] }).appAPI
    if (typeof appApi?.writeLog !== 'function') {
      if (!hasWarnedMissingIpcLogRef.current) {
        console.debug('appAPI.writeLog is unavailable in this runtime; IPC log persistence is skipped.')
        hasWarnedMissingIpcLogRef.current = true
      }
      return
    }

    void appApi
      .writeLog({ level, eventType, message, occurredAt })
      .catch((error: unknown) => console.error('failed to write log via IPC:', error))
  }, [])

  const applySettings = useCallback((settings: UiSettings): void => {
    const nextUiInterval = Math.max(1, Math.floor(settings.uiRefreshIntervalSeconds))
    const nextBackendInterval = Math.max(1, Math.floor(settings.backendCollectionIntervalSeconds))

    setUiRefreshIntervalSeconds(nextUiInterval)
    setAutoRefreshEnabled(settings.autoRefreshEnabled)
    setBackendCollectionIntervalSeconds(nextBackendInterval)
    setDraftUiRefreshIntervalSeconds(nextUiInterval)
    setDraftAutoRefreshEnabled(settings.autoRefreshEnabled)
    setDraftBackendCollectionIntervalSeconds(nextBackendInterval)
    setHistorySearchDebounceMs(Math.max(100, Math.floor(settings.historySearchDebounceMs)))
    setHistoryDefaultPageSize(settings.historyDefaultPageSize)
  }, [])

  const loadWorkbooks = useCallback(
    async (source: 'initial' | 'manual' | 'auto'): Promise<void> => {
      if (isFetchingRef.current) {
        addLog('warning', '一覧取得をスキップしました。前回の取得が完了していません。')
        return
      }

      isFetchingRef.current = true
      setIsFetching(true)
      setFetchStatus('loading')
      setErrorMessage(null)

      try {
        const result = await fetchCurrentWorkbooks()

        setBooks((current) => (areBooksShallowEqual(current, result.workbooks) ? current : result.workbooks))
        setCollectedAt((current) => (current === result.collectedAt ? current : result.collectedAt))
        setCollectionIntervalSeconds((current) =>
          current === result.collectionIntervalSeconds ? current : result.collectionIntervalSeconds
        )
        setLastError((current) => {
          const same =
            current?.code === result.lastError?.code &&
            current?.message === result.lastError?.message &&
            current?.occurredAt === result.lastError?.occurredAt
          return same ? current : result.lastError
        })
        setApiStatus('connected')
        setFetchStatus('success')
        setSelectedId((current) =>
          current && result.workbooks.some((book) => book.id === current) ? current : null
        )
        setCheckedIds((current) => {
          const filtered = current.filter((id) => result.workbooks.some((book) => book.id === id))
          return filtered.length === current.length ? current : filtered
        })

        if (!result.collectedAt) {
          addLog('info', 'まだ収集が完了していません。')
        } else if (result.workbooks.length === 0) {
          addLog('info', '現在開いている Excel ブックはありません。')
        } else {
          const sourceLabel = source === 'auto' ? '定期更新' : source === 'manual' ? '手動更新' : '初期表示'
          addLog('info', `${sourceLabel}により一覧取得に成功しました。${result.workbooks.length}件。`)
        }

        if (result.lastError) {
          addLog('warning', `直近収集エラー: ${result.lastError.message}`)
        }
      } catch (error) {
        const message =
          error instanceof Error
            ? error.message
            : 'API に接続できません。FastAPI が起動しているか確認してください。'

        setApiStatus('disconnected')
        setFetchStatus('error')
        setErrorMessage(message)
        addLog('error', `一覧取得に失敗しました。${message}`)
      } finally {
        isFetchingRef.current = false
        setIsFetching(false)
      }
    },
    [addLog]
  )

  useEffect(() => {
    void loadWorkbooks('initial')
  }, [loadWorkbooks])

  useEffect(() => {
    const loadUiSettings = async (): Promise<void> => {
      try {
        const settings = await window.appAPI.loadSettings()
        applySettings(settings)
        addLog('info', '設定を読み込みました。')
      } catch (error) {
        const message = error instanceof Error ? error.message : '設定読み込みに失敗しました。'
        addLog('error', message)
      }
    }

    void loadUiSettings()
  }, [addLog, applySettings])

  useEffect(() => {
    if (!autoRefreshEnabled) {
      return undefined
    }

    const intervalMs = Math.max(
      1,
      uiRefreshIntervalSeconds > 0
        ? uiRefreshIntervalSeconds
        : defaultUiRefreshIntervalSeconds
    ) * 1000

    const timerId = window.setInterval(() => {
      void loadWorkbooks('auto')
    }, intervalMs)

    return () => window.clearInterval(timerId)
  }, [autoRefreshEnabled, uiRefreshIntervalSeconds, loadWorkbooks])

  useEffect(() => {
    if (!activeDivider) {
      return undefined
    }

    const onPointerMove = (event: PointerEvent): void => {
      const root = splitPaneRef.current
      if (!root) {
        return
      }
      const rect = root.getBoundingClientRect()
      if (activeDivider === 'top-bottom') {
        const nextTop = event.clientY - rect.top
        const maxTop = Math.max(minTopRegionHeight, rect.height - minBottomPaneHeight)
        const clamped = Math.max(minTopRegionHeight, Math.min(nextTop, maxTop))
        setTopRegionHeight(clamped)
        return
      }

      const upperRect = upperPaneRef.current?.getBoundingClientRect()
      if (!upperRect) {
        return
      }
      const nextMessageHeight = event.clientY - upperRect.top
      const maxMessageHeight = Math.max(minMessageHeight, upperRect.height - minTableHeight)
      const clampedMessageHeight = Math.max(minMessageHeight, Math.min(nextMessageHeight, maxMessageHeight))
      setMessageHeight(clampedMessageHeight)
    }

    const onPointerUp = (): void => {
      setActiveDivider(null)
    }

    window.addEventListener('pointermove', onPointerMove)
    window.addEventListener('pointerup', onPointerUp)
    return () => {
      window.removeEventListener('pointermove', onPointerMove)
      window.removeEventListener('pointerup', onPointerUp)
    }
  }, [activeDivider, minBottomPaneHeight])

  useEffect(() => {
    const clampPaneHeight = (): void => {
      const root = splitPaneRef.current
      if (!root) {
        return
      }
      const maxTop = Math.max(minTopRegionHeight, root.clientHeight - minBottomPaneHeight)
      const clampedTop = Math.max(minTopRegionHeight, Math.min(topRegionHeight, maxTop))
      const effectiveTopHeight = isLogExpanded ? clampedTop : Math.max(minTopRegionHeight, root.clientHeight - minBottomPaneHeight - dividerHeight)
      setTopRegionHeight(clampedTop)
      setMessageHeight((current) => {
        const maxMessageHeight = Math.max(minMessageHeight, effectiveTopHeight - minTableHeight)
        return Math.max(minMessageHeight, Math.min(current, maxMessageHeight))
      })
    }

    clampPaneHeight()
    window.addEventListener('resize', clampPaneHeight)
    return () => window.removeEventListener('resize', clampPaneHeight)
  }, [dividerHeight, isLogExpanded, minBottomPaneHeight, minTopRegionHeight, minMessageHeight, minTableHeight, topRegionHeight])

  const statusMessage = getStatusMessage(
    apiStatus,
    fetchStatus,
    collectedAt,
    books,
    errorMessage,
    lastError
  )

  const displayLogs: UiLogEntry[] = [
      {
        id: 'current-status',
        occurredAt: new Date().toISOString(),
        level: apiStatus === 'disconnected' ? 'error' : lastError ? 'warning' : 'info',
        eventType: apiStatus === 'disconnected' ? 'API' : 'SYSTEM',
        message: statusMessage
      },
      ...logs
  ]

  return (
    <main className="appShell">
      <header className="topBar">
        <div className="appTitleGroup">
          <div className="screenTitle">現在開いているブック一覧</div>
          <span className={`apiBadge ${apiStatus}`}>{getApiStatusLabel(apiStatus)}</span>
        </div>
        <div className="toolbar">
          <label className="autoRefreshToggle">
            <input
              type="checkbox"
              className="tinyCheckbox"
              checked={autoRefreshEnabled}
              onChange={(event) => {
                const enabled = event.currentTarget.checked
                setAutoRefreshEnabled(enabled)
                addLog('info', `定期更新を${enabled ? 'ON' : 'OFF'}にしました。`)
              }}
            />
            <span>定期更新</span>
          </label>
          <button type="button" className="toolbarButton" onClick={() => void loadWorkbooks('manual')}>
            {isFetching ? '取得中...' : '一覧更新'}
          </button>
          <button
            type="button"
            className="toolbarButton"
            onClick={() => {
              setDraftUiRefreshIntervalSeconds(uiRefreshIntervalSeconds)
              setDraftAutoRefreshEnabled(autoRefreshEnabled)
              setDraftBackendCollectionIntervalSeconds(backendCollectionIntervalSeconds)
              setIsSettingsModalOpen(true)
            }}
          >
            設定
          </button>
        </div>
      </header>

      <section className="statusStrip" aria-label="ブック一覧ステータス">
        <div className="statusItem">
          <span className="statusLabel">最終収集</span>
          <span className="statusValue">{formatDateTime(collectedAt)}</span>
        </div>
        <div className="statusItem">
          <span className="statusLabel">収集間隔</span>
          <span className="statusValue">{collectionIntervalSeconds || backendCollectionIntervalSeconds} 秒</span>
        </div>
        <div className="statusItem">
          <span className="statusLabel">ブック数</span>
          <span className="statusValue">{books.length} 件</span>
        </div>
        <div className="statusItem statusItemWide">
          <span className="statusLabel">直近エラー</span>
          <span className={lastError ? 'statusValue warningText' : 'statusValue successText'}>
            {lastError ? lastError.message : 'エラーなし'}
          </span>
        </div>
      </section>

      <section
        ref={splitPaneRef}
        className={`splitPaneArea ${isLogExpanded ? 'log-expanded' : 'log-collapsed'}`}
        aria-label="一覧とログ"
      >
        <div ref={upperPaneRef} className="upperPane" style={isLogExpanded ? { height: `${topRegionHeight}px` } : undefined}>
          <div className="messagePane" style={{ height: `${messageHeight}px` }}>
            <MessagePanel logs={displayLogs} />
          </div>
          <div
            className="innerPaneDivider"
            role="separator"
            aria-orientation="horizontal"
            aria-label="状態メッセージと一覧の境界"
            onPointerDown={(event) => {
              event.preventDefault()
              setActiveDivider('message-table')
            }}
          />
          <div className="tablePane">
            <ExcelBookTable
              books={books}
              selectedId={selectedId}
              onSelect={setSelectedId}
              checkedIds={checkedIds}
              onCheckedIdsChange={setCheckedIds}
            />
          </div>
        </div>
        <div
          className="paneDivider"
          role="separator"
          aria-orientation="horizontal"
          aria-label="一覧とログの境界"
          onPointerDown={(event) => {
            event.preventDefault()
            setActiveDivider('top-bottom')
          }}
        />
        <div className={`lowerPane ${isLogExpanded ? 'expanded' : 'collapsed'}`}>
          <LogPanel logs={displayLogs} expanded={isLogExpanded} onToggle={() => setIsLogExpanded((value) => !value)} />
        </div>
      </section>
      {isSettingsModalOpen ? (
        <div className="settingsModalBackdrop" role="dialog" aria-modal="true" aria-label="設定">
          <div className="settingsModal">
            <div className="settingsHeader">設定</div>
            <label className="settingsField">
              <span>UI更新間隔（秒）</span>
              <input
                type="number"
                min={1}
                className="settingsInput"
                value={draftUiRefreshIntervalSeconds}
                onChange={(event) =>
                  setDraftUiRefreshIntervalSeconds(Math.max(1, Number(event.currentTarget.value) || 1))
                }
              />
            </label>
            <label className="settingsField settingsToggle">
              <input
                type="checkbox"
                className="tinyCheckbox"
                checked={draftAutoRefreshEnabled}
                onChange={(event) => setDraftAutoRefreshEnabled(event.currentTarget.checked)}
              />
              <span>自動更新ON/OFF</span>
            </label>
            <label className="settingsField">
              <span>Backend収集間隔（秒）</span>
              <input
                type="number"
                min={1}
                className="settingsInput"
                value={draftBackendCollectionIntervalSeconds}
                onChange={(event) =>
                  setDraftBackendCollectionIntervalSeconds(Math.max(1, Number(event.currentTarget.value) || 1))
                }
              />
            </label>
            <div className="settingsActions">
              <button type="button" className="toolbarButton" onClick={() => setIsSettingsModalOpen(false)}>
                キャンセル
              </button>
              <button
                type="button"
                className="toolbarButton"
                onClick={() => {
                  void (async () => {
                    try {
                      const nextSettings: UiSettings = {
                        schemaVersion: 1,
                        uiRefreshIntervalSeconds: draftUiRefreshIntervalSeconds,
                        autoRefreshEnabled: draftAutoRefreshEnabled,
                        backendCollectionIntervalSeconds: draftBackendCollectionIntervalSeconds,
                        historySearchDebounceMs,
                        historyDefaultPageSize
                      }
                      const saved = await window.appAPI.saveSettings(nextSettings)
                      applySettings(saved)
                      setIsSettingsModalOpen(false)
                      addLog('info', '設定を保存しました。')
                    } catch (error) {
                      const message = error instanceof Error ? error.message : '設定保存に失敗しました。'
                      addLog('error', message)
                    }
                  })()
                }}
              >
                保存
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </main>
  )
}
