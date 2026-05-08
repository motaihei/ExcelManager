import type {
  WorkbookHistoryDeleteResult,
  WorkbookHistoryApi,
  WorkbookHistoryApiResponse,
  WorkbookHistoryListApiData,
  WorkbookHistoryListView,
  WorkbookHistorySearchCondition,
  WorkbookHistoryItem
} from '../types/workbookHistory'
import type { WorkbookActionResultApi } from '../types/excelBook'

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

function classifyFetchFailure(error: unknown): 'NETWORK_OR_CORS' | 'HTTP' | 'BUSINESS' | 'RESPONSE_FORMAT' | 'UNKNOWN' {
  if (error instanceof TypeError && error.message.toLowerCase().includes('failed to fetch')) {
    return 'NETWORK_OR_CORS'
  }
  if (error instanceof Error && error.message.startsWith('HTTP ')) {
    return 'HTTP'
  }
  if (error instanceof Error && error.message.startsWith('BUSINESS_ERROR:')) {
    return 'BUSINESS'
  }
  if (error instanceof Error && error.message.includes('data が空')) {
    return 'RESPONSE_FORMAT'
  }
  return 'UNKNOWN'
}

function toWorkbookHistoryItem(item: WorkbookHistoryApi): WorkbookHistoryItem {
  return {
    id: item.id,
    name: item.name,
    fullPath: item.full_path,
    extension: item.extension,
    fileSize: item.file_size,
    lastModifiedAt: item.last_modified_at,
    createdAt: item.created_at,
    updatedAt: item.updated_at,
    lastOpenedAt: item.last_opened_at,
    lastScannedAt: item.last_scanned_at,
    detectedSource: item.detected_source
  }
}

function toWorkbookHistoryListView(data: WorkbookHistoryListApiData): WorkbookHistoryListView {
  return {
    items: data.items.map(toWorkbookHistoryItem),
    page: data.page,
    pageSize: data.page_size,
    totalCount: data.total_count,
    totalPages: data.total_pages,
    hasPrevious: data.has_previous,
    hasNext: data.has_next
  }
}

function buildQueryString(condition: WorkbookHistorySearchCondition): string {
  const params = new URLSearchParams()
  params.set('page', String(condition.page))
  params.set('page_size', String(condition.pageSize))
  params.set('query', condition.query)
  params.set('search_target', condition.searchTarget)
  params.set('regex', String(condition.regex))
  params.set('case_sensitive', String(condition.caseSensitive))
  params.set('source_filter', condition.sourceFilter)
  params.set('date_field', condition.dateField)
  params.set('sort_key', condition.sortKey)
  params.set('sort_direction', condition.sortDirection)

  if (condition.extensions.length > 0 && condition.extensions.length < 4) {
    params.set('extensions', condition.extensions.join(','))
  }
  if (condition.dateFrom) {
    params.set('date_from', condition.dateFrom)
  }
  if (condition.dateTo) {
    params.set('date_to', condition.dateTo)
  }

  return params.toString()
}

export async function fetchWorkbookHistory(
  condition: WorkbookHistorySearchCondition,
  signal?: AbortSignal
): Promise<WorkbookHistoryListView> {
  const queryString = buildQueryString(condition)
  const endpoint = `${apiBaseUrl}/workbooks/history?${queryString}`

  try {
    const response = await fetch(endpoint, {
      signal,
      headers: {
        Accept: 'application/json'
      }
    })

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText || 'API request failed'}`)
    }

    const body = (await response.json()) as WorkbookHistoryApiResponse<WorkbookHistoryListApiData>
    if (!body.success) {
      throw new Error(`BUSINESS_ERROR: ${body.error?.message ?? 'API レスポンスが success=false を返しました。'}`)
    }
    if (!body.data) {
      throw new Error('API レスポンスの data が空です。')
    }

    return toWorkbookHistoryListView(body.data)
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw error
    }
    const category = classifyFetchFailure(error)
    const detail = error instanceof Error ? error.message.replace(/^BUSINESS_ERROR:\s*/, '') : '不明なエラー'
    if (category === 'NETWORK_OR_CORS') {
      throw new Error(
        `履歴一覧取得に失敗しました [${category}] endpoint=${endpoint} detail=API到達不可またはCORS拒否の可能性があります (${detail})`
      )
    }
    throw new Error(`履歴一覧取得に失敗しました [${category}] endpoint=${endpoint} detail=${detail}`)
  }
}

export async function showHistoryWorkbooks(workbookIds: string[]): Promise<WorkbookHistoryDeleteResult[]> {
  const endpoint = `${apiBaseUrl}/workbooks/actions/show`
  const response = await fetch(endpoint, {
    method: 'POST',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ workbook_ids: workbookIds })
  })
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}: ${response.statusText || 'API request failed'}`)
  }
  const body = (await response.json()) as WorkbookHistoryApiResponse<WorkbookActionResultApi[]>
  if (!body.success) {
    throw new Error(body.error?.message ?? 'API レスポンスが success=false を返しました。')
  }
  return (body.data ?? []).map((item) => ({
    workbookId: item.workbook_id,
    status: item.status,
    message: item.message
  }))
}

export async function deleteWorkbookHistory(workbookIds: number[]): Promise<WorkbookHistoryDeleteResult[]> {
  const endpoint = `${apiBaseUrl}/workbooks/history/delete`
  const response = await fetch(endpoint, {
    method: 'POST',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ workbook_ids: workbookIds })
  })
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}: ${response.statusText || 'API request failed'}`)
  }
  const body = (await response.json()) as WorkbookHistoryApiResponse<WorkbookActionResultApi[]>
  if (!body.success) {
    throw new Error(body.error?.message ?? 'API レスポンスが success=false を返しました。')
  }
  return (body.data ?? []).map((item) => ({
    workbookId: item.workbook_id,
    status: item.status,
    message: item.message
  }))
}
