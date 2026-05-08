export type ApiErrorApi = {
  code: string
  message: string
  occurred_at: string | null
}

export type ApiError = {
  code: string
  message: string
  occurredAt: string | null
}

export type ApiResponse<T> = {
  success: boolean
  data: T | null
  error: ApiErrorApi | null
}

export type WorkbookApi = {
  name: string
  full_path: string | null
  saved: boolean
  read_only: boolean
  temporary_id: string | null
}

export type CurrentWorkbooksApiData = {
  collected_at: string | null
  collection_interval_seconds: number
  last_error: ApiErrorApi | null
  workbooks: WorkbookApi[]
}

export type ExcelBook = {
  id: string
  name: string
  fullPath: string | null
  saved: boolean
  readOnly: boolean
  temporaryId: string | null
}

export type CurrentWorkbooksView = {
  collectedAt: string | null
  collectionIntervalSeconds: number
  lastError: ApiError | null
  workbooks: ExcelBook[]
}

export type WorkbookActionStatus = 'success' | 'failed'

export type WorkbookActionResultApi = {
  workbook_id: string
  status: WorkbookActionStatus
  message: string
}

export type WorkbookActionResult = {
  workbookId: string
  status: WorkbookActionStatus
  message: string
}

export type FetchStatus = 'idle' | 'loading' | 'success' | 'error'
export type ApiStatus = 'checking' | 'connected' | 'disconnected'
export type UiLogLevel = 'info' | 'warning' | 'error'
export type UiLogEventType = 'API' | 'USER' | 'SYSTEM'

export type UiLogEntry = {
  id: string
  occurredAt: string
  level: UiLogLevel
  eventType?: UiLogEventType
  message: string
}
