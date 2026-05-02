export {}

type UiSettings = {
  schemaVersion: number
  uiRefreshIntervalSeconds: number
  autoRefreshEnabled: boolean
  backendCollectionIntervalSeconds: number
}

type UiLogPayload = {
  level: 'info' | 'warning' | 'error'
  eventType: 'API' | 'USER' | 'SYSTEM'
  message: string
  occurredAt?: string
}

declare global {
  interface Window {
    appAPI: {
      ping: () => string
      loadSettings: () => Promise<UiSettings>
      saveSettings: (settings: UiSettings) => Promise<UiSettings>
      writeLog: (payload: UiLogPayload) => Promise<void>
      selectFolder: () => Promise<string | null>
    }
  }
}
