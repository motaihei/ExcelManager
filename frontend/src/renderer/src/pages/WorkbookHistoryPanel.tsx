import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { WorkbookHistoryTable } from '../components/WorkbookHistoryTable'
import { deleteWorkbookHistory, fetchWorkbookHistory, showHistoryWorkbooks } from '../services/workbookHistoryService'
import type {
  HistoryDateField,
  HistoryPageSize,
  HistorySortKey,
  SearchTarget,
  SortDirection,
  SourceFilter,
  WorkbookHistoryItem,
  WorkbookHistorySearchCondition
} from '../types/workbookHistory'

const extensionOptions = ['.xlsx', '.xlsm', '.xls', '.xlsb']

type UiSettings = {
  schemaVersion: number
  uiRefreshIntervalSeconds: number
  autoRefreshEnabled: boolean
  backendCollectionIntervalSeconds: number
  historySearchDebounceMs: number
  historyDefaultPageSize: HistoryPageSize
}

const defaultUiSettings: UiSettings = {
  schemaVersion: 1,
  uiRefreshIntervalSeconds: 30,
  autoRefreshEnabled: true,
  backendCollectionIntervalSeconds: 10,
  historySearchDebounceMs: 300,
  historyDefaultPageSize: 50
}

function getApiStatusLabel(apiStatus: 'checking' | 'connected' | 'disconnected'): string {
  if (apiStatus === 'connected') return 'API接続中'
  if (apiStatus === 'disconnected') return 'API未接続'
  return '接続確認中'
}

function toIsoDate(value: string): string | null {
  const normalized = value.trim()
  if (!normalized) return null
  return normalized
}

export function WorkbookHistoryPanel(): JSX.Element {
  const [apiStatus, setApiStatus] = useState<'checking' | 'connected' | 'disconnected'>('checking')
  const [isFetching, setIsFetching] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [items, setItems] = useState<WorkbookHistoryItem[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [checkedIds, setCheckedIds] = useState<number[]>([])

  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState<HistoryPageSize>(50)
  const [totalCount, setTotalCount] = useState(0)
  const [totalPages, setTotalPages] = useState(0)

  const [query, setQuery] = useState('')
  const [debouncedQuery, setDebouncedQuery] = useState('')
  const [searchTarget, setSearchTarget] = useState<SearchTarget>('both')
  const [regex, setRegex] = useState(false)
  const [caseSensitive, setCaseSensitive] = useState(false)

  const [sourceFilter, setSourceFilter] = useState<SourceFilter>('all')
  const [extensions, setExtensions] = useState<string[]>([...extensionOptions])
  const [dateField, setDateField] = useState<HistoryDateField>('updated_at')
  const [dateFrom, setDateFrom] = useState<string>('')
  const [dateTo, setDateTo] = useState<string>('')
  const [sortKey, setSortKey] = useState<HistorySortKey>('updated_at')
  const [sortDirection, setSortDirection] = useState<SortDirection>('desc')
  const [isAdvancedSearchOpen, setIsAdvancedSearchOpen] = useState(false)

  const [settings, setSettings] = useState<UiSettings>(defaultUiSettings)
  const abortRef = useRef<AbortController | null>(null)
  const requestIdRef = useRef(0)

  useEffect(() => {
    void (async () => {
      try {
        const loaded = await window.appAPI.loadSettings()
        const normalized: UiSettings = {
          ...defaultUiSettings,
          ...loaded,
          historyDefaultPageSize:
            loaded.historyDefaultPageSize === 20 || loaded.historyDefaultPageSize === 50 || loaded.historyDefaultPageSize === 100
              ? loaded.historyDefaultPageSize
              : 50,
          historySearchDebounceMs: Math.max(100, Number(loaded.historySearchDebounceMs) || 300)
        }
        setSettings(normalized)
        setPageSize(normalized.historyDefaultPageSize)
      } catch {
        setSettings(defaultUiSettings)
      }
    })()
  }, [])

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedQuery(query), settings.historySearchDebounceMs)
    return () => window.clearTimeout(timer)
  }, [query, settings.historySearchDebounceMs])

  const searchCondition = useMemo<WorkbookHistorySearchCondition>(
    () => ({
      page,
      pageSize,
      query: debouncedQuery,
      searchTarget,
      regex,
      caseSensitive,
      sourceFilter,
      extensions,
      dateField,
      dateFrom: toIsoDate(dateFrom),
      dateTo: toIsoDate(dateTo),
      sortKey,
      sortDirection
    }),
    [page, pageSize, debouncedQuery, searchTarget, regex, caseSensitive, sourceFilter, extensions, dateField, dateFrom, dateTo, sortKey, sortDirection]
  )

  const loadHistory = useCallback(async (): Promise<void> => {
    requestIdRef.current += 1
    const requestId = requestIdRef.current

    if (abortRef.current) {
      abortRef.current.abort()
    }
    const controller = new AbortController()
    abortRef.current = controller

    setIsFetching(true)
    setErrorMessage(null)
    try {
      const result = await fetchWorkbookHistory(searchCondition, controller.signal)
      if (requestId !== requestIdRef.current) {
        return
      }
      setItems(result.items)
      setApiStatus('connected')
      setTotalCount(result.totalCount)
      setTotalPages(result.totalPages)
      setSelectedId((current) => (current && result.items.some((item) => item.id === current) ? current : null))
      setCheckedIds((current) => current.filter((id) => result.items.some((item) => item.id === id)))
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') {
        return
      }
      setApiStatus('disconnected')
      setItems([])
      setTotalCount(0)
      setTotalPages(0)
      setErrorMessage(error instanceof Error ? error.message : '履歴一覧を取得できませんでした。')
    } finally {
      if (requestId === requestIdRef.current) {
        setIsFetching(false)
      }
    }
  }, [searchCondition])

  useEffect(() => {
    void loadHistory()
    return () => {
      abortRef.current?.abort()
    }
  }, [loadHistory])

  const resetToFirstPage = useCallback(() => setPage(1), [])

  const onSortChange = useCallback((nextSortKey: HistorySortKey, nextSortDirection: SortDirection) => {
    setSortKey(nextSortKey)
    setSortDirection(nextSortDirection)
    setPage(1)
  }, [])

  const pageButtons = useMemo(() => {
    if (totalPages <= 0) return []
    const from = Math.max(1, page - 2)
    const to = Math.min(totalPages, page + 2)
    const values: number[] = []
    for (let value = from; value <= to; value += 1) {
      values.push(value)
    }
    return values
  }, [page, totalPages])

  const fromCount = totalCount === 0 ? 0 : (page - 1) * pageSize + 1
  const toCount = totalCount === 0 ? 0 : Math.min(page * pageSize, totalCount)

  const resolveHistoryTargets = useCallback((): WorkbookHistoryItem[] => {
    if (checkedIds.length > 0) {
      return items.filter((item) => checkedIds.includes(item.id))
    }
    if (selectedId != null) {
      return items.filter((item) => item.id === selectedId)
    }
    return items
  }, [checkedIds, items, selectedId])

  const runShow = useCallback(async (): Promise<void> => {
    const targets = resolveHistoryTargets()
    if (targets.length === 0) {
      setErrorMessage('表示対象がありません。')
      return
    }
    try {
      const results = await showHistoryWorkbooks(targets.map((item) => item.fullPath))
      if (results.length === 0) {
        throw new Error('表示対象を特定できませんでした。履歴行のフルパスを確認してください。')
      }
      const failed = results.find((item) => item.status !== 'success')
      if (failed) {
        throw new Error(failed.message || '表示に失敗しました。')
      }
      setErrorMessage(null)
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : '表示に失敗しました。')
    }
  }, [resolveHistoryTargets])

  const runDelete = useCallback(async (): Promise<void> => {
    const targets = resolveHistoryTargets()
    if (targets.length === 0) {
      setErrorMessage('削除対象がありません。')
      return
    }
    try {
      await deleteWorkbookHistory(targets.map((item) => item.id))
      setCheckedIds([])
      setSelectedId(null)
      setErrorMessage(null)
      await loadHistory()
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : '履歴削除に失敗しました。')
    }
  }, [loadHistory, resolveHistoryTargets])

  return (
    <main className="appShell historyPanelShell">
      <header className="topBar">
        <div className="appTitleGroup">
          <div className="screenTitle">履歴</div>
          <span className={`apiBadge ${apiStatus}`}>{getApiStatusLabel(apiStatus)}</span>
        </div>
        <div className="toolbar">
          <button type="button" className="toolbarButton" onClick={() => void runShow()} disabled={isFetching}>
            表示
          </button>
          <button type="button" className="toolbarButton" onClick={() => void runDelete()} disabled={isFetching}>
            履歴から削除
          </button>
          <button type="button" className="toolbarButton" onClick={() => void loadHistory()} disabled={isFetching}>
            {isFetching ? '取得中...' : '一覧更新'}
          </button>
        </div>
      </header>

      <section className="historySearchPanel">
        <div className="historySearchRow">
          <input
            type="text"
            className="historySearchInput"
            value={query}
            onChange={(event) => {
              setQuery(event.currentTarget.value)
              resetToFirstPage()
            }}
            placeholder="検索文字列"
          />
          <button
            type="button"
            className="toolbarButton"
            onClick={() => {
              setQuery('')
              setRegex(false)
              setCaseSensitive(false)
              setSearchTarget('both')
              setSourceFilter('all')
              setExtensions([...extensionOptions])
              setDateField('updated_at')
              setDateFrom('')
              setDateTo('')
              setSortKey('updated_at')
              setSortDirection('desc')
              setPage(1)
            }}
          >
            クリア
          </button>
          <label className="autoRefreshToggle">
            <input type="checkbox" className="tinyCheckbox" checked={regex} onChange={(event) => { setRegex(event.currentTarget.checked); resetToFirstPage() }} />
            <span>正規表現</span>
          </label>
          <label className="autoRefreshToggle">
            <input
              type="checkbox"
              className="tinyCheckbox"
              checked={caseSensitive}
              onChange={(event) => {
                setCaseSensitive(event.currentTarget.checked)
                resetToFirstPage()
              }}
            />
            <span>大文字小文字区別</span>
          </label>
          <select
            value={searchTarget}
            onChange={(event) => {
              setSearchTarget(event.currentTarget.value as SearchTarget)
              resetToFirstPage()
            }}
          >
            <option value="both">ブック名 + フルパス</option>
            <option value="name">ブック名</option>
            <option value="full_path">フルパス</option>
          </select>
          <button type="button" className="toolbarButton" onClick={() => setIsAdvancedSearchOpen((prev) => !prev)}>
            拡張検索 {isAdvancedSearchOpen ? '▲' : '▼'}
          </button>
        </div>

        {isAdvancedSearchOpen ? (
          <div className="historyAdvancedRow">
            <label>
              検知元
              <select
                value={sourceFilter}
                onChange={(event) => {
                  setSourceFilter(event.currentTarget.value as SourceFilter)
                  resetToFirstPage()
                }}
              >
                <option value="all">すべて</option>
                <option value="opened">開いたブック</option>
                <option value="scanned">フォルダスキャン</option>
              </select>
            </label>
            <div className="historyExtensions">
              {extensionOptions.map((extension) => {
                const checked = extensions.includes(extension)
                return (
                  <label key={extension}>
                    <input
                      type="checkbox"
                      className="tinyCheckbox"
                      checked={checked}
                      onChange={(event) => {
                        const isChecked = event.currentTarget.checked
                        setExtensions((current) => {
                          const next = isChecked ? [...current, extension] : current.filter((value) => value !== extension)
                          return extensionOptions.filter((value) => next.includes(value))
                        })
                        resetToFirstPage()
                      }}
                    />
                    <span>{extension}</span>
                  </label>
                )
              })}
            </div>
            <label>
              日付項目
              <select
                value={dateField}
                onChange={(event) => {
                  setDateField(event.currentTarget.value as HistoryDateField)
                  resetToFirstPage()
                }}
              >
                <option value="updated_at">更新日時</option>
                <option value="created_at">初回登録日時</option>
                <option value="last_opened_at">最終オープン日時</option>
                <option value="last_scanned_at">最終スキャン日時</option>
                <option value="last_modified_at">ファイル最終更新日時</option>
              </select>
            </label>
            <label>
              開始日
              <input type="date" value={dateFrom} onChange={(event) => { setDateFrom(event.currentTarget.value); resetToFirstPage() }} />
            </label>
            <label>
              終了日
              <input type="date" value={dateTo} onChange={(event) => { setDateTo(event.currentTarget.value); resetToFirstPage() }} />
            </label>
          </div>
        ) : null}
      </section>

      <section className="statusStrip historyPagingStrip">
        <div className="statusItem">
          <span className="statusLabel">表示件数</span>
          <select
            value={pageSize}
            onChange={(event) => {
              setPageSize(Number(event.currentTarget.value) as HistoryPageSize)
              setPage(1)
            }}
          >
            <option value={20}>20</option>
            <option value={50}>50</option>
            <option value={100}>100</option>
          </select>
        </div>
        <div className="statusItem statusItemWide">
          <span className="statusValue">全 {totalCount.toLocaleString('ja-JP')} 件中 {fromCount.toLocaleString('ja-JP')} - {toCount.toLocaleString('ja-JP')} 件を表示</span>
        </div>
      </section>

      {errorMessage ? <section className="messageArea"><div className="messageBox">{errorMessage}</div></section> : null}

      <WorkbookHistoryTable
        items={items}
        selectedId={selectedId}
        onSelect={setSelectedId}
        checkedIds={checkedIds}
        onCheckedIdsChange={setCheckedIds}
        sortKey={sortKey}
        sortDirection={sortDirection}
        onSortChange={onSortChange}
        disabled={isFetching}
        onContextAction={async (action, item) => {
          try {
            if (action === 'show') {
              const results = await showHistoryWorkbooks([item.fullPath])
              if (results.length === 0) {
                throw new Error('表示対象を特定できませんでした。履歴行のフルパスを確認してください。')
              }
              const failed = results.find((result) => result.status !== 'success')
              if (failed) {
                throw new Error(failed.message || '表示に失敗しました。')
              }
              setErrorMessage(null)
              return
            }

            await deleteWorkbookHistory([item.id])
            setErrorMessage(null)
            await loadHistory()
          } catch (error) {
            setErrorMessage(error instanceof Error ? error.message : '操作に失敗しました。')
          }
        }}
      />

      <section className="historyPagerFooter">
        <button type="button" className="toolbarButton" onClick={() => setPage(1)} disabled={page <= 1 || isFetching}>First</button>
        <button type="button" className="toolbarButton" onClick={() => setPage((value) => Math.max(1, value - 1))} disabled={page <= 1 || isFetching}>＜</button>
        {pageButtons.map((pageNo) => (
          <button
            key={pageNo}
            type="button"
            className={`toolbarButton ${pageNo === page ? 'historyPageButtonActive' : ''}`}
            onClick={() => setPage(pageNo)}
            disabled={isFetching}
          >
            {pageNo}
          </button>
        ))}
        <button
          type="button"
          className="toolbarButton"
          onClick={() => setPage((value) => Math.min(totalPages || 1, value + 1))}
          disabled={page >= totalPages || totalPages === 0 || isFetching}
        >
          ＞
        </button>
        <button
          type="button"
          className="toolbarButton"
          onClick={() => setPage(totalPages || 1)}
          disabled={page >= totalPages || totalPages === 0 || isFetching}
        >
          Last
        </button>
      </section>
    </main>
  )
}
