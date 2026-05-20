import { useEffect, useMemo, useRef, useState } from 'react'
import type { HistorySortKey, SortDirection, WorkbookHistoryItem } from '../types/workbookHistory'

type ColumnKey =
  | 'name'
  | 'fullPath'
  | 'extension'
  | 'fileSize'
  | 'lastModifiedAt'
  | 'createdAt'
  | 'updatedAt'
  | 'lastOpenedAt'
  | 'lastScannedAt'
  | 'detectedSource'

type ColumnWidthState = Record<ColumnKey, number>

type WorkbookHistoryTableProps = {
  items: WorkbookHistoryItem[]
  selectedId: number | null
  onSelect: (id: number) => void
  onRowDoubleClick?: (item: WorkbookHistoryItem) => Promise<void> | void
  checkedIds: number[]
  onCheckedIdsChange: (ids: number[]) => void
  sortKey: HistorySortKey
  sortDirection: SortDirection
  onSortChange: (sortKey: HistorySortKey, sortDirection: SortDirection) => void
  disabled?: boolean
  onContextAction?: (action: 'show' | 'delete', item: WorkbookHistoryItem) => Promise<void> | void
}

const defaultColumnWidths: ColumnWidthState = {
  name: 200,
  fullPath: 420,
  extension: 90,
  fileSize: 110,
  lastModifiedAt: 160,
  createdAt: 160,
  updatedAt: 160,
  lastOpenedAt: 160,
  lastScannedAt: 160,
  detectedSource: 110
}

const checkColumnWidth = 34
const minColumnWidth = 60

const sortableColumnMap: Record<ColumnKey, HistorySortKey> = {
  name: 'name',
  fullPath: 'full_path',
  extension: 'extension',
  fileSize: 'file_size',
  lastModifiedAt: 'last_modified_at',
  createdAt: 'created_at',
  updatedAt: 'updated_at',
  lastOpenedAt: 'last_opened_at',
  lastScannedAt: 'last_scanned_at',
  detectedSource: 'updated_at'
}

function formatDateTime(value: string | null): string {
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

function formatFileSize(value: number | null): string {
  if (value == null) {
    return '-'
  }
  return value.toLocaleString('ja-JP')
}

function formatDetectedSource(source: WorkbookHistoryItem['detectedSource']): string {
  if (source === 'opened') return '開いたブック'
  if (source === 'scanned') return 'フォルダスキャン'
  if (source === 'both') return '両方'
  return '未分類'
}

export function WorkbookHistoryTable({
  items,
  selectedId,
  onSelect,
  onRowDoubleClick,
  checkedIds,
  onCheckedIdsChange,
  sortKey,
  sortDirection,
  onSortChange,
  disabled = false,
  onContextAction
}: WorkbookHistoryTableProps): JSX.Element {
  const tableRef = useRef<HTMLTableElement | null>(null)
  const [columnWidths, setColumnWidths] = useState<ColumnWidthState>(defaultColumnWidths)
  const [resizingColumn, setResizingColumn] = useState<ColumnKey | null>(null)
  const [contextMenu, setContextMenu] = useState<{ x: number; y: number; item: WorkbookHistoryItem } | null>(null)
  const checkedIdSet = useMemo(() => new Set(checkedIds), [checkedIds])
  const allChecked = items.length > 0 && checkedIds.length === items.length
  const tableWidth = useMemo(
    () => checkColumnWidth + Object.values(columnWidths).reduce((total, width) => total + width, 0),
    [columnWidths]
  )

  const toggleSort = (column: ColumnKey): void => {
    const nextSortKey = sortableColumnMap[column]
    if (sortKey !== nextSortKey) {
      onSortChange(nextSortKey, 'asc')
      return
    }
    if (sortDirection === 'asc') {
      onSortChange(nextSortKey, 'desc')
      return
    }
    onSortChange('updated_at', 'desc')
  }

  const getSortMark = (column: ColumnKey): string => {
    const mapped = sortableColumnMap[column]
    if (sortKey !== mapped) {
      return ''
    }
    return sortDirection === 'asc' ? ' ▲' : ' ▼'
  }

  useEffect(() => {
    if (!contextMenu) {
      return undefined
    }
    const close = (): void => setContextMenu(null)
    window.addEventListener('click', close)
    return () => window.removeEventListener('click', close)
  }, [contextMenu])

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

  const toggleChecked = (id: number, checked: boolean): void => {
    if (checked) {
      onCheckedIdsChange(checkedIds.filter((value) => value !== id))
      return
    }
    onCheckedIdsChange([...checkedIds, id])
  }

  return (
    <div className="tableFrame">
      <table
        ref={tableRef}
        className="workbookGrid historyGrid"
        style={{ minWidth: `${tableWidth}px`, width: `${tableWidth}px` }}
      >
        <colgroup>
          <col className="colCheck" style={{ width: `${checkColumnWidth}px` }} />
          <col style={{ width: `${columnWidths.name}px` }} />
          <col style={{ width: `${columnWidths.fullPath}px` }} />
          <col style={{ width: `${columnWidths.extension}px` }} />
          <col style={{ width: `${columnWidths.fileSize}px` }} />
          <col style={{ width: `${columnWidths.lastModifiedAt}px` }} />
          <col style={{ width: `${columnWidths.createdAt}px` }} />
          <col style={{ width: `${columnWidths.updatedAt}px` }} />
          <col style={{ width: `${columnWidths.lastOpenedAt}px` }} />
          <col style={{ width: `${columnWidths.lastScannedAt}px` }} />
          <col style={{ width: `${columnWidths.detectedSource}px` }} />
        </colgroup>
        <thead>
          <tr>
            <th className="colCheck">
              <input
                type="checkbox"
                className="tinyCheckbox"
                checked={allChecked}
                disabled={disabled}
                onChange={(event) => {
                  if (event.currentTarget.checked) {
                    onCheckedIdsChange(items.map((item) => item.id))
                    return
                  }
                  onCheckedIdsChange([])
                }}
                aria-label="全選択"
              />
            </th>
            {[
              ['name', 'ブック名'],
              ['fullPath', 'フルパス'],
              ['extension', '拡張子'],
              ['fileSize', 'サイズ'],
              ['lastModifiedAt', 'ファイル最終更新'],
              ['createdAt', '初回登録'],
              ['updatedAt', '最終検知'],
              ['lastOpenedAt', '最終オープン'],
              ['lastScannedAt', '最終スキャン'],
              ['detectedSource', '検知元']
            ].map(([column, label]) => {
              const key = column as ColumnKey
              return (
                <th key={key} className="sortableHeader" data-col-key={key} onClick={() => !disabled && toggleSort(key)}>
                  {label}
                  {getSortMark(key)}
                  <span
                    className="columnResizeHandle"
                    role="separator"
                    aria-orientation="vertical"
                    onClick={(event) => {
                      event.preventDefault()
                      event.stopPropagation()
                    }}
                    onPointerDown={(event) => {
                      event.preventDefault()
                      event.stopPropagation()
                      setResizingColumn(key)
                    }}
                    onDoubleClick={(event) => {
                      event.preventDefault()
                      event.stopPropagation()
                      autoFitColumn(key)
                    }}
                  />
                </th>
              )
            })}
          </tr>
        </thead>
        <tbody>
          {items.length === 0 ? (
            <tr>
              <td className="emptyCell" colSpan={11}>
                検索条件に一致するブックはありません。
              </td>
            </tr>
          ) : (
            items.map((item) => {
              const checked = checkedIdSet.has(item.id)
              return (
                <tr
                  key={item.id}
                  className={selectedId === item.id ? 'selected' : undefined}
                  onContextMenu={(event) => {
                    event.preventDefault()
                    if (disabled) return
                    onSelect(item.id)
                    setContextMenu({ x: event.clientX, y: event.clientY, item })
                  }}
                  onClick={() => {
                    if (disabled) return
                    onSelect(item.id)
                  }}
                  onDoubleClick={() => {
                    if (disabled) return
                    onSelect(item.id)
                    void onRowDoubleClick?.(item)
                  }}
                >
                  <td className="colCheck">
                    <input
                      type="checkbox"
                      className="tinyCheckbox"
                      disabled={disabled}
                      checked={checked}
                      onChange={(event) => {
                        event.stopPropagation()
                        onSelect(item.id)
                        toggleChecked(item.id, checked)
                      }}
                    />
                  </td>
                  <td data-col-key="name" title={item.name}>{item.name}</td>
                  <td className="historyPathCell" data-col-key="fullPath" title={item.fullPath}>
                    <span>{item.fullPath}</span>
                    <button
                      type="button"
                      className="historyPathCopyButton"
                      onClick={(event) => {
                        event.stopPropagation()
                        void navigator.clipboard.writeText(item.fullPath)
                      }}
                      title="フルパスをコピー"
                    >
                      コピー
                    </button>
                  </td>
                  <td data-col-key="extension">{item.extension}</td>
                  <td data-col-key="fileSize">{formatFileSize(item.fileSize)}</td>
                  <td data-col-key="lastModifiedAt">{formatDateTime(item.lastModifiedAt)}</td>
                  <td data-col-key="createdAt">{formatDateTime(item.createdAt)}</td>
                  <td data-col-key="updatedAt">{formatDateTime(item.updatedAt)}</td>
                  <td data-col-key="lastOpenedAt">{formatDateTime(item.lastOpenedAt)}</td>
                  <td data-col-key="lastScannedAt">{formatDateTime(item.lastScannedAt)}</td>
                  <td data-col-key="detectedSource">{formatDetectedSource(item.detectedSource)}</td>
                </tr>
              )
            })
          )}
        </tbody>
      </table>
      {contextMenu ? (
        <div className="contextMenu" style={{ top: `${contextMenu.y}px`, left: `${contextMenu.x}px` }}>
          <button type="button" className="contextMenuItem" onClick={() => { void onContextAction?.('show', contextMenu.item); setContextMenu(null) }}>表示</button>
          <button
            type="button"
            className="contextMenuItem"
            onClick={() => {
              const folder = contextMenu.item.fullPath.includes('\\')
                ? contextMenu.item.fullPath.substring(0, contextMenu.item.fullPath.lastIndexOf('\\'))
                : contextMenu.item.fullPath
              void navigator.clipboard.writeText(folder)
              setContextMenu(null)
            }}
          >
            フォルダを開く
          </button>
          <button type="button" className="contextMenuItem" onClick={() => { void navigator.clipboard.writeText(contextMenu.item.fullPath); setContextMenu(null) }}>パスコピー</button>
          <button type="button" className="contextMenuItem" onClick={() => { void navigator.clipboard.writeText(contextMenu.item.name); setContextMenu(null) }}>ブック名コピー</button>
          <button type="button" className="contextMenuItem" onClick={() => { void onContextAction?.('delete', contextMenu.item); setContextMenu(null) }}>履歴から削除</button>
        </div>
      ) : null}
    </div>
  )
}
