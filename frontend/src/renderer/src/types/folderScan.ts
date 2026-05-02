import type { ApiErrorApi, ApiResponse } from './excelBook'

export type FolderScanStatus = 'queued' | 'running' | 'success' | 'partial_success' | 'failed'

export type FolderScanRequest = {
  targetPath: string
  includeHidden: boolean
}

export type FolderScanAcceptedApiData = {
  scan_run_id: number
  status: FolderScanStatus
  target_path: string
  message: string
}

export type FolderScanRunApiData = {
  scan_run_id: number
  status: FolderScanStatus
  target_path: string
  found_count: number
  registered_count: number
  error_count: number
  queued_at: string | null
  started_at: string | null
  finished_at: string | null
}

export type FolderScanErrorApiData = {
  target_path: string
  error_type: string | null
  error_message: string
  occurred_at: string | null
}

export type FolderScanErrorsApiData = {
  scan_run_id: number
  errors: FolderScanErrorApiData[]
}

export type FolderScanAccepted = {
  scanRunId: number
  status: FolderScanStatus
  targetPath: string
  message: string
}

export type FolderScanRun = {
  scanRunId: number
  status: FolderScanStatus
  targetPath: string
  foundCount: number
  registeredCount: number
  errorCount: number
  queuedAt: string | null
  startedAt: string | null
  finishedAt: string | null
}

export type FolderScanError = {
  targetPath: string
  errorType: string | null
  errorMessage: string
  occurredAt: string | null
}

export type FolderScanApiResponse<T> = ApiResponse<T>
export type FolderScanApiError = ApiErrorApi
