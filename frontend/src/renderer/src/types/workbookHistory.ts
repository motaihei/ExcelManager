import type { ApiErrorApi, ApiResponse } from './excelBook'

export type DetectedSource = 'opened' | 'scanned' | 'both' | 'unknown'
export type SearchTarget = 'name' | 'full_path' | 'both'
export type SourceFilter = 'all' | 'opened' | 'scanned'
export type SortDirection = 'asc' | 'desc'
export type HistoryPageSize = 20 | 50 | 100

export type HistorySortKey =
  | 'name'
  | 'full_path'
  | 'extension'
  | 'file_size'
  | 'last_modified_at'
  | 'created_at'
  | 'updated_at'
  | 'last_opened_at'
  | 'last_scanned_at'

export type HistoryDateField =
  | 'updated_at'
  | 'created_at'
  | 'last_opened_at'
  | 'last_scanned_at'
  | 'last_modified_at'

export type WorkbookHistoryApi = {
  id: number
  name: string
  full_path: string
  extension: string
  file_size: number | null
  last_modified_at: string | null
  created_at: string
  updated_at: string
  last_opened_at: string | null
  last_scanned_at: string | null
  detected_source: DetectedSource
}

export type WorkbookHistoryListApiData = {
  items: WorkbookHistoryApi[]
  page: number
  page_size: number
  total_count: number
  total_pages: number
  has_previous: boolean
  has_next: boolean
}

export type WorkbookHistoryItem = {
  id: number
  name: string
  fullPath: string
  extension: string
  fileSize: number | null
  lastModifiedAt: string | null
  createdAt: string
  updatedAt: string
  lastOpenedAt: string | null
  lastScannedAt: string | null
  detectedSource: DetectedSource
}

export type WorkbookHistoryListView = {
  items: WorkbookHistoryItem[]
  page: number
  pageSize: number
  totalCount: number
  totalPages: number
  hasPrevious: boolean
  hasNext: boolean
}

export type WorkbookHistorySearchCondition = {
  page: number
  pageSize: HistoryPageSize
  query: string
  searchTarget: SearchTarget
  regex: boolean
  caseSensitive: boolean
  sourceFilter: SourceFilter
  extensions: string[]
  dateField: HistoryDateField
  dateFrom: string | null
  dateTo: string | null
  sortKey: HistorySortKey
  sortDirection: SortDirection
}

export type WorkbookHistoryApiResponse<T> = ApiResponse<T>
export type WorkbookHistoryApiError = ApiErrorApi

export type WorkbookHistoryDeleteResult = {
  workbookId: string
  status: 'success' | 'failed'
  message: string
}
