import { contextBridge, ipcRenderer } from 'electron'

type UiSettings = {
  schemaVersion: number
  uiRefreshIntervalSeconds: number
  autoRefreshEnabled: boolean
  backendCollectionIntervalSeconds: number
  historySearchDebounceMs: number
  historyDefaultPageSize: 20 | 50 | 100
}

type UiLogPayload = {
  level: 'info' | 'warning' | 'error'
  eventType: 'API' | 'USER' | 'SYSTEM'
  message: string
  occurredAt?: string
}

const appAPI = {
  ping: (): string => 'pong',
  loadSettings: async (): Promise<UiSettings> => ipcRenderer.invoke('settings:load'),
  saveSettings: async (settings: UiSettings): Promise<UiSettings> => ipcRenderer.invoke('settings:save', settings),
  writeLog: async (payload: UiLogPayload): Promise<void> => ipcRenderer.invoke('log:write', payload),
  selectFolder: async (): Promise<string | null> => ipcRenderer.invoke('dialog:select-folder')
}

if (process.contextIsolated) {
  contextBridge.exposeInMainWorld('appAPI', appAPI)
} else {
  window.appAPI = appAPI
}