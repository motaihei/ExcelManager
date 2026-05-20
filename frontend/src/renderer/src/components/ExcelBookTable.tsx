import { useEffect, useMemo, useRef, useState } from 'react'
import type { ExcelBook } from '../types/excelBook'

type ExcelBookTableProps = {
  books: ExcelBook[]
  selectedId: string | null
  onSelect: (id: string) => void
  onRowDoubleClick?: (id: string) => Promise<void> | void
  checkedIds: string[]
  onCheckedIdsChange: (ids: string[]) => void
  onContextAction?: (
    action: 'show' | 'save' | 'close' | 'arrange' | 'open-folder',
    workbookId: string
  ) => Promise<void> | void
}

type SortKey = 'name' | 'fullPath' | 'saved' | 'readOnly'
type SortDirection = 'asc' | 'desc' | null
type ColumnKey = 'name' | 'fullPath' | 'saved' | 'readOnly'

type ColumnWidthState = Record<ColumnKey, number>

const defaultColumnWidths: ColumnWidthState = {
  name: 220,
  fullPath: 580,
  saved: 110,
  readOnly: 90
}

const checkColumnWidth = 34
const minColumnWidth = 0

export function ExcelBookTable({
  books,
  selectedId,
  onSelect,
  onRowDoubleClick,
  checkedIds,
  onCheckedIdsChange,
  onContextAction
}: ExcelBookTableProps): JSX.Element {
  const tableRef = useRef<HTMLTableElement | null>(null)
  const [sortKey, setSortKey] = useState<SortKey | null>(null)
  const [sortDirection, setSortDirection] = useState<SortDirection>(null)
  const [columnWidths, setColumnWidths] = useState<ColumnWidthState>(defaultColumnWidths)
  const [resizingColumn, setResizingColumn] = useState<ColumnKey | null>(null)
  const [contextMenu, setContextMenu] = useState<{ x: number; y: number; book: ExcelBook } | null>(null)

  const checkedIdSet = useMemo(() => new Set(checkedIds), [checkedIds])
  const allChecked = books.length > 0 && checkedIds.length === books.length
  const tableWidth = useMemo(
    () => checkColumnWidth + Object.values(columnWidths).reduce((total, width) => total + width, 0),
    [columnWidths]
  )

  const sortedBooks = useMemo(() => {
    const values = [...books]
    if (!sortKey || !sortDirection) {
      values.sort((left, right) => left.name.localeCompare(right.name, 'ja'))
      return values
    }

    const direction = sortDirection === 'asc' ? 1 : -1
    values.sort((left, right) => {
      if (sortKey === 'saved' || sortKey === 'readOnly') {
        const l = left[sortKey] ? 1 : 0
        const r = right[sortKey] ? 1 : 0
        return (l - r) * direction
      }

      const l = (left[sortKey] ?? '').toLocaleLowerCase()
      const r = (right[sortKey] ?? '').toLocaleLowerCase()
      if (l < r) return -1 * direction
      if (l > r) return 1 * direction
      return 0
    })
    return values
  }, [books, sortDirection, sortKey])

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

  return (
    <div className="tableFrame">
      <table ref={tableRef} className="workbookGrid" style={{ minWidth: `${tableWidth}px`, width: `${tableWidth}px` }}>
        <colgroup>
          <col className="colCheck" style={{ width: `${checkColumnWidth}px` }} />
          <col className="colName" style={{ width: `${columnWidths.name}px` }} />
          <col className="colPath" style={{ width: `${columnWidths.fullPath}px` }} />
          <col className="colSaved" style={{ width: `${columnWidths.saved}px` }} />
          <col className="colReadonly" style={{ width: `${columnWidths.readOnly}px` }} />
        </colgroup>
        <thead>
          <tr>
            <th className="colCheck">
              <input
                type="checkbox"
                className="tinyCheckbox"
                checked={allChecked}
                onChange={(event) => {
                  if (event.currentTarget.checked) {
                    onCheckedIdsChange(books.map((book) => book.id))
                    return
                  }
                  onCheckedIdsChange([])
                }}
                aria-label="全選択"
              />
            </th>
            <th className="colName sortableHeader" data-col-key="name" onClick={() => toggleSort('name')}>
              ブック名{getSortMark('name')}
              <span
                className="columnResizeHandle"
                role="separator"
                aria-orientation="vertical"
                aria-label="ブック名列の幅変更"
                onClick={(event) => {
                  event.preventDefault()
                  event.stopPropagation()
                }}
                onPointerDown={(event) => {
                  event.preventDefault()
                  event.stopPropagation()
                  setResizingColumn('name')
                }}
                onDoubleClick={(event) => {
                  event.preventDefault()
                  event.stopPropagation()
                  autoFitColumn('name')
                }}
              />
            </th>
            <th className="colPath sortableHeader" data-col-key="fullPath" onClick={() => toggleSort('fullPath')}>
              フルパス{getSortMark('fullPath')}
              <span
                className="columnResizeHandle"
                role="separator"
                aria-orientation="vertical"
                aria-label="フルパス列の幅変更"
                onClick={(event) => {
                  event.preventDefault()
                  event.stopPropagation()
                }}
                onPointerDown={(event) => {
                  event.preventDefault()
                  event.stopPropagation()
                  setResizingColumn('fullPath')
                }}
                onDoubleClick={(event) => {
                  event.preventDefault()
                  event.stopPropagation()
                  autoFitColumn('fullPath')
                }}
              />
            </th>
            <th className="colSaved sortableHeader" data-col-key="saved" onClick={() => toggleSort('saved')}>
              保存状態{getSortMark('saved')}
              <span
                className="columnResizeHandle"
                role="separator"
                aria-orientation="vertical"
                aria-label="保存状態列の幅変更"
                onClick={(event) => {
                  event.preventDefault()
                  event.stopPropagation()
                }}
                onPointerDown={(event) => {
                  event.preventDefault()
                  event.stopPropagation()
                  setResizingColumn('saved')
                }}
                onDoubleClick={(event) => {
                  event.preventDefault()
                  event.stopPropagation()
                  autoFitColumn('saved')
                }}
              />
            </th>
            <th className="colReadonly sortableHeader" data-col-key="readOnly" onClick={() => toggleSort('readOnly')}>
              読専{getSortMark('readOnly')}
            </th>
          </tr>
        </thead>
        <tbody>
          {books.length === 0 ? (
            <tr>
              <td className="emptyCell" colSpan={5}>
                表示できるブックはありません。
              </td>
            </tr>
          ) : (
            sortedBooks.map((book) => {
              const pathText = book.fullPath ?? '未保存ブック'
              const selected = selectedId === book.id
              const checked = checkedIdSet.has(book.id)

              return (
                <tr
                  key={book.id}
                  className={selected ? 'selected' : undefined}
                  onContextMenu={(event) => {
                    event.preventDefault()
                    onSelect(book.id)
                    if (!checked) {
                      onCheckedIdsChange([...checkedIds, book.id])
                    }
                    setContextMenu({ x: event.clientX, y: event.clientY, book })
                  }}
                  onClick={() => {
                    onSelect(book.id)
                    if (!checked) {
                      onCheckedIdsChange([...checkedIds, book.id])
                    }
                  }}
                  onDoubleClick={() => {
                    onSelect(book.id)
                    if (!checked) {
                      onCheckedIdsChange([...checkedIds, book.id])
                    }
                    void onRowDoubleClick?.(book.id)
                  }}
                >
                  <td className="colCheck">
                    <input
                      type="checkbox"
                      className="tinyCheckbox"
                      checked={checked}
                      onChange={(event) => {
                        event.stopPropagation()
                        onSelect(book.id)
                        if (checked) {
                          onCheckedIdsChange(checkedIds.filter((id) => id !== book.id))
                        } else {
                          onCheckedIdsChange([...checkedIds, book.id])
                        }
                      }}
                      aria-label={`${book.name} を選択`}
                    />
                  </td>
                  <td className="colName" data-col-key="name" title={book.name}>
                    {book.name}
                  </td>
                  <td className="colPath" data-col-key="fullPath" title={pathText}>
                    {pathText}
                  </td>
                  <td className="colSaved" data-col-key="saved">
                    <span className={book.saved ? 'statePill stateSaved' : 'statePill stateUnsaved'}>
                      {book.saved ? '保存済み' : '未保存'}
                    </span>
                  </td>
                  <td className="colReadonly" data-col-key="readOnly">
                    <span className={book.readOnly ? 'statePill stateReadonly' : 'statePill stateNormal'}>
                      {book.readOnly ? '読専' : '通常'}
                    </span>
                  </td>
                </tr>
              )
            })
          )}
        </tbody>
      </table>
      {contextMenu ? (
        <div className="contextMenu" style={{ top: `${contextMenu.y}px`, left: `${contextMenu.x}px` }}>
          <button type="button" className="contextMenuItem" onClick={() => { void onContextAction?.('show', contextMenu.book.id); setContextMenu(null) }}>表示</button>
          <button type="button" className="contextMenuItem" onClick={() => { void onContextAction?.('save', contextMenu.book.id); setContextMenu(null) }}>保存</button>
          <button type="button" className="contextMenuItem" onClick={() => { void onContextAction?.('close', contextMenu.book.id); setContextMenu(null) }}>閉じる</button>
          <button type="button" className="contextMenuItem" onClick={() => { void onContextAction?.('arrange', contextMenu.book.id); setContextMenu(null) }}>ウィンドウ整列</button>
          <button type="button" className="contextMenuItem" onClick={() => { void onContextAction?.('open-folder', contextMenu.book.id); setContextMenu(null) }}>フォルダを開く</button>
          <button type="button" className="contextMenuItem" onClick={() => { if (contextMenu.book.fullPath) { void navigator.clipboard.writeText(contextMenu.book.fullPath) }; setContextMenu(null) }}>パスコピー</button>
          <button type="button" className="contextMenuItem" onClick={() => { void navigator.clipboard.writeText(contextMenu.book.name); setContextMenu(null) }}>ブック名コピー</button>
        </div>
      ) : null}
    </div>
  )
}
