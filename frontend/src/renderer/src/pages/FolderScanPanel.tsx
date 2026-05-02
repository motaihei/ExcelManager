import { useCallback, useEffect, useRef, useState } from 'react'
import {
  fetchFolderScanErrors,
  fetchFolderScanRun,
  startFolderScan
} from '../services/folderScanService'
import type { FolderScanError, FolderScanRun, FolderScanStatus } from '../types/folderScan'

const terminalStatuses: FolderScanStatus[] = ['success', 'partial_success', 'failed']
type SortKey = 'targetPath' | 'errorType' | 'errorMessage' | 'occurredAt'
type SortDirection = 'asc' | 'desc' | null
type ColumnKey = SortKey
type ColumnWidthState = Record<ColumnKey, number>

const defaultColumnWidths: ColumnWidthState = {
  targetPath: 420,
  errorType: 130,
  errorMessage: 300,
  occurredAt: 170
}

const minColumnWidth = 0

function getStatusLabel(status: FolderScanStatus | null): string {
  if (status === 'queued') return '受付済み'
  if (status === 'running') return '実行中'
  if (status === 'success') return '完了'
  if (status === 'partial_success') return '一部失敗あり'
  if (status === 'failed') return '失敗'
  return '未実行'
}

function formatDateTime(value: string | null | undefined): string {
  if (!value) {
    return '-'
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

export function FolderScanPanel(): JSX.Element {
  const [targetPath, setTargetPath] = useState('')
  const [includeHidden, setIncludeHidden] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [isPolling, setIsPolling] = useState(false)
  const [scanRunId, setScanRunId] = useState<number | null>(null)
  const [scanRun, setScanRun] = useState<FolderScanRun | null>(null)
  const [errors, setErrors] = useState<FolderScanError[]>([])
  const [message, setMessage] = useState('対象フォルダを入力してスキャンを開始してください。')
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [sortKey, setSortKey] = useState<SortKey | null>(null)
  const [sortDirection, setSortDirection] = useState<SortDirection>(null)
  const [columnWidths, setColumnWidths] = useState<ColumnWidthState>(defaultColumnWidths)
  const [resizingColumn, setResizingColumn] = useState<ColumnKey | null>(null)
  const timerRef = useRef<number | null>(null)
  const tableRef = useRef<HTMLTableElement | null>(null)

  const stopPolling = useCallback((): void => {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current)
      timerRef.current = null
    }
    setIsPolling(false)
  }, [])

  const loadErrors = useCallback(async (id: number): Promise<void> => {
    const nextErrors = await fetchFolderScanErrors(id)
    setErrors(nextErrors)
  }, [])

  const pollScanRun = useCallback(
    async (id: number): Promise<void> => {
      try {
        const nextRun = await fetchFolderScanRun(id)
        setScanRun(nextRun)
        setErrorMessage(null)
        setMessage(`スキャン状態を更新しました。status=${getStatusLabel(nextRun.status)}`)

        if (terminalStatuses.includes(nextRun.status)) {
          stopPolling()
          if (nextRun.status === 'partial_success' || nextRun.status === 'failed') {
            await loadErrors(id)
          }
          return
        }

        timerRef.current = window.setTimeout(() => {
          void pollScanRun(id)
        }, 1000)
      } catch (error) {
        stopPolling()
        const nextMessage = error instanceof Error ? error.message : 'スキャン状態取得に失敗しました。'
        setErrorMessage(nextMessage)
        setMessage(nextMessage)
      }
    },
    [loadErrors, stopPolling]
  )

  useEffect(() => {
    return () => stopPolling()
  }, [stopPolling])

  const onStartScan = async (): Promise<void> => {
    const trimmedPath = targetPath.trim()
    if (!trimmedPath) {
      setErrorMessage('対象フォルダパスを入力してください。')
      return
    }

    stopPolling()
    setIsSubmitting(true)
    setErrors([])
    setScanRun(null)
    setScanRunId(null)
    setErrorMessage(null)
    setMessage('フォルダスキャンを受付中です。')

    try {
      const accepted = await startFolderScan({
        targetPath: trimmedPath,
        includeHidden
      })
      setScanRunId(accepted.scanRunId)
      setMessage(accepted.message)
      setScanRun({
        scanRunId: accepted.scanRunId,
        status: accepted.status,
        targetPath: accepted.targetPath,
        foundCount: 0,
        registeredCount: 0,
        errorCount: 0,
        queuedAt: null,
        startedAt: null,
        finishedAt: null
      })
      setIsPolling(!terminalStatuses.includes(accepted.status))
      await pollScanRun(accepted.scanRunId)
    } catch (error) {
      const nextMessage = error instanceof Error ? error.message : 'フォルダスキャン開始に失敗しました。'
      setErrorMessage(nextMessage)
      setMessage(nextMessage)
    } finally {
      setIsSubmitting(false)
    }
  }

  const onSelectFolder = async (): Promise<void> => {
    if (running) {
      return
    }

    try {
      if (typeof window.appAPI.selectFolder !== 'function') {
        throw new Error('フォルダ選択機能がまだ読み込まれていません。UIアプリを再起動してください。')
      }
      const selectedPath = await window.appAPI.selectFolder()
      if (!selectedPath) {
        return
      }
      setTargetPath(selectedPath)
      setErrorMessage(null)
      setMessage('対象フォルダを選択しました。')
    } catch (error) {
      const nextMessage = error instanceof Error ? error.message : 'フォルダ選択に失敗しました。'
      setErrorMessage(nextMessage)
      setMessage(nextMessage)
    }
  }

  const running = isSubmitting || isPolling

  const sortedErrors = (() => {
    const values = [...errors]
    if (!sortKey || !sortDirection) {
      return values
    }

    const direction = sortDirection === 'asc' ? 1 : -1
    values.sort((left, right) => {
      const leftValue = (left[sortKey] ?? '').toString().toLocaleLowerCase()
      const rightValue = (right[sortKey] ?? '').toString().toLocaleLowerCase()
      if (leftValue < rightValue) return -1 * direction
      if (leftValue > rightValue) return 1 * direction
      return 0
    })
    return values
  })()

  const toggleSort = (nextKey: SortKey): void => {
    if (sortKey !== nextKey) {
      setSortKey(nextKey)
      setSortDirection('asc')
      return
    }

    if (sortDirection === 'asc') {
      setSortDirection('desc')
      return
    }

    if (sortDirection === 'desc') {
      setSortDirection(null)
      setSortKey(null)
      return
    }

    setSortDirection('asc')
  }

  const getSortMark = (key: SortKey): string => {
    if (sortKey !== key || !sortDirection) {
      return ''
    }
    return sortDirection === 'asc' ? ' ▲' : ' ▼'
  }

  const autoFitColumn = (columnKey: ColumnKey): void => {
    const table = tableRef.current
    if (!table) {
      return
    }

    const cellNodeList = table.querySelectorAll<HTMLElement>(`[data-col-key="${columnKey}"]`)
    if (cellNodeList.length === 0) {
      return
    }

    let maxMeasuredWidth = 0
    for (const cell of cellNodeList) {
      maxMeasuredWidth = Math.max(maxMeasuredWidth, Math.ceil(cell.scrollWidth + 16))
    }

    const autoFitted = Math.max(minColumnWidth, maxMeasuredWidth)
    setColumnWidths((current) => ({ ...current, [columnKey]: autoFitted }))
  }

  useEffect(() => {
    if (!resizingColumn) {
      return undefined
    }

    const onPointerMove = (event: PointerEvent): void => {
      setColumnWidths((current) => {
        const nextWidth = current[resizingColumn] + event.movementX
        const clamped = Math.max(minColumnWidth, nextWidth)
        if (clamped === current[resizingColumn]) {
          return current
        }
        return { ...current, [resizingColumn]: clamped }
      })
    }

    const onPointerUp = (): void => {
      setResizingColumn(null)
    }

    window.addEventListener('pointermove', onPointerMove)
    window.addEventListener('pointerup', onPointerUp)

    return () => {
      window.removeEventListener('pointermove', onPointerMove)
      window.removeEventListener('pointerup', onPointerUp)
    }
  }, [resizingColumn])

  return (
    <main className="panelShell">
      <header className="panelHeader">
        <div>
          <div className="screenTitle">フォルダスキャン</div>
        </div>
        <div className={`scanStatusBadge ${scanRun?.status ?? 'idle'}`}>{getStatusLabel(scanRun?.status ?? null)}</div>
      </header>

      <section className="scanControlStrip" aria-label="フォルダスキャン条件">
        <label className="scanPathField">
          <span className="fieldLabel">対象フォルダ</span>
          <input
            type="text"
            className="scanPathInput"
            value={targetPath}
            onChange={(event) => setTargetPath(event.currentTarget.value)}
            disabled={running}
          />
        </label>
        <button type="button" className="toolbarButton" onClick={() => void onSelectFolder()} disabled={running}>
          参照
        </button>
        <label className="autoRefreshToggle">
          <input
            type="checkbox"
            className="tinyCheckbox"
            checked={includeHidden}
            onChange={(event) => setIncludeHidden(event.currentTarget.checked)}
            disabled={running}
          />
          <span>隠しファイル/フォルダを含める</span>
        </label>
        <button type="button" className="toolbarButton" onClick={() => void onStartScan()} disabled={running}>
          {running ? '実行中...' : 'スキャン開始'}
        </button>
      </section>

      <section className="statusStrip" aria-label="フォルダスキャンステータス">
        <div className="statusItem">
          <span className="statusLabel">実行ID</span>
          <span className="statusValue">{scanRunId ?? '-'}</span>
        </div>
        <div className="statusItem">
          <span className="statusLabel">ステータス</span>
          <span className="statusValue">{getStatusLabel(scanRun?.status ?? null)}</span>
        </div>
        <div className="statusItem">
          <span className="statusLabel">検出</span>
          <span className="statusValue">{scanRun?.foundCount ?? 0} 件</span>
        </div>
        <div className="statusItem">
          <span className="statusLabel">登録</span>
          <span className="statusValue">{scanRun?.registeredCount ?? 0} 件</span>
        </div>
        <div className="statusItem">
          <span className="statusLabel">エラー</span>
          <span className={scanRun?.errorCount ? 'statusValue warningText' : 'statusValue successText'}>
            {scanRun?.errorCount ?? 0} 件
          </span>
        </div>
      </section>

      <section className="scanContentGrid">
        <div className="scanSummaryPane">
          <div className="scanSectionTitle">実行情報</div>
          <table className="detailGrid">
            <tbody>
              <tr>
                <th>対象フォルダ</th>
                <td>{(scanRun?.targetPath ?? targetPath.trim()) || '-'}</td>
              </tr>
              <tr>
                <th>開始</th>
                <td>{formatDateTime(scanRun?.startedAt)}</td>
              </tr>
              <tr>
                <th>終了</th>
                <td>{formatDateTime(scanRun?.finishedAt)}</td>
              </tr>
              <tr>
                <th>メッセージ</th>
                <td className={errorMessage ? 'warningText' : undefined}>{errorMessage ?? message}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div className="scanErrorsPane">
          <div className="scanSectionTitle">エラー詳細</div>
          <div className="tableFrame scanErrorTableFrame">
            <table ref={tableRef} className="scanErrorGrid">
              <colgroup>
                <col className="scanErrorPath" style={{ width: `${columnWidths.targetPath}px` }} />
                <col className="scanErrorType" style={{ width: `${columnWidths.errorType}px` }} />
                <col className="scanErrorMessage" style={{ width: `${columnWidths.errorMessage}px` }} />
                <col className="scanErrorTime" style={{ width: `${columnWidths.occurredAt}px` }} />
              </colgroup>
              <thead>
                <tr>
                  <th className="scanErrorPath sortableHeader" data-col-key="targetPath" onClick={() => toggleSort('targetPath')}>
                    対象パス{getSortMark('targetPath')}
                    <span
                      className="columnResizeHandle"
                      role="separator"
                      aria-orientation="vertical"
                      aria-label="対象パス列の幅変更"
                      onPointerDown={(event) => {
                        event.preventDefault()
                        event.stopPropagation()
                        setResizingColumn('targetPath')
                      }}
                      onDoubleClick={(event) => {
                        event.preventDefault()
                        event.stopPropagation()
                        autoFitColumn('targetPath')
                      }}
                    />
                  </th>
                  <th className="scanErrorType sortableHeader" data-col-key="errorType" onClick={() => toggleSort('errorType')}>
                    種別{getSortMark('errorType')}
                    <span
                      className="columnResizeHandle"
                      role="separator"
                      aria-orientation="vertical"
                      aria-label="種別列の幅変更"
                      onPointerDown={(event) => {
                        event.preventDefault()
                        event.stopPropagation()
                        setResizingColumn('errorType')
                      }}
                      onDoubleClick={(event) => {
                        event.preventDefault()
                        event.stopPropagation()
                        autoFitColumn('errorType')
                      }}
                    />
                  </th>
                  <th className="scanErrorMessage sortableHeader" data-col-key="errorMessage" onClick={() => toggleSort('errorMessage')}>
                    メッセージ{getSortMark('errorMessage')}
                    <span
                      className="columnResizeHandle"
                      role="separator"
                      aria-orientation="vertical"
                      aria-label="メッセージ列の幅変更"
                      onPointerDown={(event) => {
                        event.preventDefault()
                        event.stopPropagation()
                        setResizingColumn('errorMessage')
                      }}
                      onDoubleClick={(event) => {
                        event.preventDefault()
                        event.stopPropagation()
                        autoFitColumn('errorMessage')
                      }}
                    />
                  </th>
                  <th className="scanErrorTime sortableHeader" data-col-key="occurredAt" onClick={() => toggleSort('occurredAt')}>
                    発生日時{getSortMark('occurredAt')}
                    <span
                      className="columnResizeHandle"
                      role="separator"
                      aria-orientation="vertical"
                      aria-label="発生日時列の幅変更"
                      onPointerDown={(event) => {
                        event.preventDefault()
                        event.stopPropagation()
                        setResizingColumn('occurredAt')
                      }}
                      onDoubleClick={(event) => {
                        event.preventDefault()
                        event.stopPropagation()
                        autoFitColumn('occurredAt')
                      }}
                    />
                  </th>
                </tr>
              </thead>
              <tbody>
                {errors.length === 0 ? (
                  <tr>
                    <td className="emptyCell" colSpan={4}>
                      エラー詳細はありません。
                    </td>
                  </tr>
                ) : (
                  sortedErrors.map((error, index) => (
                    <tr key={`${error.targetPath}-${index}`}>
                      <td className="scanErrorPath" data-col-key="targetPath" title={error.targetPath}>{error.targetPath}</td>
                      <td className="scanErrorType" data-col-key="errorType">{error.errorType ?? '-'}</td>
                      <td className="scanErrorMessage" data-col-key="errorMessage" title={error.errorMessage}>{error.errorMessage}</td>
                      <td className="scanErrorTime" data-col-key="occurredAt">{formatDateTime(error.occurredAt)}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </main>
  )
}
