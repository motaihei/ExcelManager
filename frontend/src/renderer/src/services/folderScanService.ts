import type {
  FolderScanAccepted,
  FolderScanAcceptedApiData,
  FolderScanApiResponse,
  FolderScanError,
  FolderScanErrorsApiData,
  FolderScanRequest,
  FolderScanRun,
  FolderScanRunApiData
} from '../types/folderScan'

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

function toFolderScanAccepted(data: FolderScanAcceptedApiData): FolderScanAccepted {
  return {
    scanRunId: data.scan_run_id,
    status: data.status,
    targetPath: data.target_path,
    message: data.message
  }
}

function toFolderScanRun(data: FolderScanRunApiData): FolderScanRun {
  return {
    scanRunId: data.scan_run_id,
    status: data.status,
    targetPath: data.target_path,
    foundCount: data.found_count,
    registeredCount: data.registered_count,
    errorCount: data.error_count,
    queuedAt: data.queued_at,
    startedAt: data.started_at,
    finishedAt: data.finished_at
  }
}

function toFolderScanError(error: FolderScanErrorsApiData['errors'][number]): FolderScanError {
  return {
    targetPath: error.target_path,
    errorType: error.error_type,
    errorMessage: error.error_message,
    occurredAt: error.occurred_at
  }
}

async function requestApi<T>(endpoint: string, init?: RequestInit): Promise<T> {
  try {
    const response = await fetch(`${apiBaseUrl}${endpoint}`, {
      ...init,
      headers: {
        Accept: 'application/json',
        ...init?.headers
      }
    })

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText || 'API request failed'}`)
    }

    const body = (await response.json()) as FolderScanApiResponse<T>
    if (!body.success) {
      throw new Error(`BUSINESS_ERROR: ${body.error?.message ?? 'API レスポンスが success=false を返しました。'}`)
    }
    if (!body.data) {
      throw new Error('API レスポンスの data が空です。')
    }
    return body.data
  } catch (error) {
    const category = classifyFetchFailure(error)
    const detail = error instanceof Error ? error.message.replace(/^BUSINESS_ERROR:\s*/, '') : '不明なエラー'
    if (category === 'NETWORK_OR_CORS') {
      throw new Error(
        `フォルダスキャンAPI呼び出しに失敗しました [${category}] endpoint=${apiBaseUrl}${endpoint} detail=API到達不可またはCORS拒否の可能性があります (${detail})`
      )
    }
    throw new Error(`フォルダスキャンAPI呼び出しに失敗しました [${category}] endpoint=${apiBaseUrl}${endpoint} detail=${detail}`)
  }
}

export async function startFolderScan(request: FolderScanRequest): Promise<FolderScanAccepted> {
  const data = await requestApi<FolderScanAcceptedApiData>('/folders/scan', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      target_path: request.targetPath,
      include_hidden: request.includeHidden
    })
  })
  return toFolderScanAccepted(data)
}

export async function fetchFolderScanRun(scanRunId: number): Promise<FolderScanRun> {
  const data = await requestApi<FolderScanRunApiData>(`/folders/scan-runs/${scanRunId}`)
  return toFolderScanRun(data)
}

export async function fetchFolderScanErrors(scanRunId: number): Promise<FolderScanError[]> {
  const data = await requestApi<FolderScanErrorsApiData>(`/folders/scan-runs/${scanRunId}/errors`)
  return data.errors.map(toFolderScanError)
}
