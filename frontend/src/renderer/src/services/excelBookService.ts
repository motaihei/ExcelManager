import type {
  ApiError,
  ApiErrorApi,
  ApiResponse,
  WorkbookActionResult,
  WorkbookActionResultApi,
  CurrentWorkbooksApiData,
  CurrentWorkbooksView,
  ExcelBook,
  WorkbookApi
} from '../types/excelBook'

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

function classifyFetchFailure(error: unknown): 'NETWORK_OR_CORS' | 'HTTP' | 'RESPONSE_FORMAT' | 'UNKNOWN' {
  if (error instanceof TypeError && error.message.toLowerCase().includes('failed to fetch')) {
    return 'NETWORK_OR_CORS'
  }
  if (error instanceof Error && error.message.startsWith('HTTP ')) {
    return 'HTTP'
  }
  if (error instanceof Error && (error.message.includes('success=false') || error.message.includes('data が空'))) {
    return 'RESPONSE_FORMAT'
  }
  return 'UNKNOWN'
}

function toApiError(error: ApiErrorApi | null): ApiError | null {
  if (!error) {
    return null
  }

  return {
    code: error.code,
    message: error.message,
    occurredAt: error.occurred_at
  }
}

function toExcelBook(workbook: WorkbookApi, index: number): ExcelBook {
  const id = workbook.full_path ?? workbook.temporary_id
  if (!id) {
    throw new Error(`Workbook id を生成できませんでした。index=${index}, name=${workbook.name}`)
  }

  return {
    id,
    name: workbook.name,
    fullPath: workbook.full_path,
    saved: workbook.saved,
    readOnly: workbook.read_only,
    temporaryId: workbook.temporary_id
  }
}

function toCurrentWorkbooksView(data: CurrentWorkbooksApiData): CurrentWorkbooksView {
  return {
    collectedAt: data.collected_at,
    collectionIntervalSeconds: data.collection_interval_seconds,
    lastError: toApiError(data.last_error),
    workbooks: data.workbooks.map(toExcelBook)
  }
}

function toWorkbookActionResult(item: WorkbookActionResultApi): WorkbookActionResult {
  return {
    workbookId: item.workbook_id,
    status: item.status,
    message: item.message
  }
}

async function postWorkbookAction(endpoint: string, workbookIds: string[]): Promise<WorkbookActionResult[]> {
  const response = await fetch(`${apiBaseUrl}${endpoint}`, {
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

  const body = (await response.json()) as ApiResponse<WorkbookActionResultApi[]>
  if (!body.success) {
    throw new Error(body.error?.message ?? 'API レスポンスが success=false を返しました。')
  }
  return (body.data ?? []).map(toWorkbookActionResult)
}

export async function fetchCurrentWorkbooks(): Promise<CurrentWorkbooksView> {
  try {
    const response = await fetch(`${apiBaseUrl}/workbooks/current`, {
      headers: {
        Accept: 'application/json'
      }
    })

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText || 'API request failed'}`)
    }

    const body = (await response.json()) as ApiResponse<CurrentWorkbooksApiData>

    if (!body.success) {
      throw new Error(body.error?.message ?? 'API レスポンスが success=false を返しました。')
    }

    if (!body.data) {
      throw new Error('API レスポンスの data が空です。')
    }

    return toCurrentWorkbooksView(body.data)
  } catch (error) {
    const category = classifyFetchFailure(error)
    if (error instanceof Error) {
      if (category === 'NETWORK_OR_CORS') {
        throw new Error(
          `ブック一覧取得に失敗しました [${category}] endpoint=${apiBaseUrl}/workbooks/current detail=API到達不可またはCORS拒否の可能性があります (${error.message})`
        )
      }
      throw new Error(
        `ブック一覧取得に失敗しました [${category}] endpoint=${apiBaseUrl}/workbooks/current detail=${error.message}`
      )
    }
    throw new Error(
      `ブック一覧取得に失敗しました [UNKNOWN] endpoint=${apiBaseUrl}/workbooks/current detail=不明なエラー`
    )
  }
}

export async function showWorkbooks(workbookIds: string[]): Promise<WorkbookActionResult[]> {
  return await postWorkbookAction('/workbooks/actions/show', workbookIds)
}

export async function saveWorkbooks(workbookIds: string[]): Promise<WorkbookActionResult[]> {
  return await postWorkbookAction('/workbooks/actions/save', workbookIds)
}

export async function closeWorkbooks(workbookIds: string[]): Promise<WorkbookActionResult[]> {
  return await postWorkbookAction('/workbooks/actions/close', workbookIds)
}

export async function arrangeWorkbooks(workbookIds: string[]): Promise<WorkbookActionResult[]> {
  return await postWorkbookAction('/workbooks/actions/arrange', workbookIds)
}

export async function openWorkbookFolders(workbookIds: string[]): Promise<WorkbookActionResult[]> {
  return await postWorkbookAction('/workbooks/actions/open-folder', workbookIds)
}
