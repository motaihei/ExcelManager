import { app, BrowserWindow, Menu, dialog, ipcMain, shell } from 'electron'
import { existsSync, mkdirSync } from 'node:fs'
import { appendFile, copyFile, readFile, rename, rm, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { electronApp, is, optimizer } from '@electron-toolkit/utils'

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

const defaultSettings: UiSettings = {
  schemaVersion: 1,
  uiRefreshIntervalSeconds: 30,
  autoRefreshEnabled: true,
  backendCollectionIntervalSeconds: 10,
  historySearchDebounceMs: 300,
  historyDefaultPageSize: 50
}

function getConfigDir(): string {
  return join(process.cwd(), 'config')
}

function getLogsDir(): string {
  return join(process.cwd(), 'logs')
}

function getSettingsPath(): string {
  return join(getConfigDir(), 'settings.json')
}

function getLogPath(): string {
  return join(getLogsDir(), 'excel_manager_ui.log')
}

function ensureDir(dir: string): void {
  if (!existsSync(dir)) {
    mkdirSync(dir, { recursive: true })
  }
}

function normalizeSettings(value: Partial<UiSettings> | null | undefined): UiSettings {
  const uiRefreshIntervalSeconds =
    typeof value?.uiRefreshIntervalSeconds === 'number' && Number.isFinite(value.uiRefreshIntervalSeconds)
      ? Math.max(1, Math.floor(value.uiRefreshIntervalSeconds))
      : defaultSettings.uiRefreshIntervalSeconds

  const backendCollectionIntervalSeconds =
    typeof value?.backendCollectionIntervalSeconds === 'number' && Number.isFinite(value.backendCollectionIntervalSeconds)
      ? Math.max(1, Math.floor(value.backendCollectionIntervalSeconds))
      : defaultSettings.backendCollectionIntervalSeconds

  const historySearchDebounceMs =
    typeof value?.historySearchDebounceMs === 'number' && Number.isFinite(value.historySearchDebounceMs)
      ? Math.max(100, Math.floor(value.historySearchDebounceMs))
      : defaultSettings.historySearchDebounceMs

  const historyDefaultPageSize =
    value?.historyDefaultPageSize === 20 || value?.historyDefaultPageSize === 50 || value?.historyDefaultPageSize === 100
      ? value.historyDefaultPageSize
      : defaultSettings.historyDefaultPageSize

  return {
    schemaVersion: defaultSettings.schemaVersion,
    uiRefreshIntervalSeconds,
    autoRefreshEnabled:
      typeof value?.autoRefreshEnabled === 'boolean' ? value.autoRefreshEnabled : defaultSettings.autoRefreshEnabled,
    backendCollectionIntervalSeconds,
    historySearchDebounceMs,
    historyDefaultPageSize
  }
}

async function saveSettingsAtomic(settings: UiSettings): Promise<void> {
  ensureDir(getConfigDir())
  const settingsPath = getSettingsPath()
  const tempPath = `${settingsPath}.tmp`
  await writeFile(tempPath, JSON.stringify(settings, null, 2), 'utf-8')
  await rename(tempPath, settingsPath)
}

async function loadSettings(): Promise<UiSettings> {
  ensureDir(getConfigDir())
  const settingsPath = getSettingsPath()
  if (!existsSync(settingsPath)) {
    await saveSettingsAtomic(defaultSettings)
    return defaultSettings
  }

  try {
    const raw = await readFile(settingsPath, 'utf-8')
    const parsed = JSON.parse(raw) as Partial<UiSettings>
    const normalized = normalizeSettings(parsed)
    if (JSON.stringify(parsed) !== JSON.stringify(normalized)) {
      await saveSettingsAtomic(normalized)
    }
    return normalized
  } catch (error) {
    const timestamp = new Date().toISOString().replace(/[:.]/g, '-')
    const invalidPath = join(getConfigDir(), `settings.invalid.${timestamp}.json`)
    await copyFile(settingsPath, invalidPath)
    await saveSettingsAtomic(defaultSettings)
    console.error('settings load failed, restored defaults:', error)
    return defaultSettings
  }
}

async function initializeUiLogFile(): Promise<void> {
  ensureDir(getLogsDir())
  const logPath = getLogPath()
  await rm(logPath, { force: true })
  await writeFile(logPath, '', 'utf-8')
}

async function writeUiLog(payload: UiLogPayload): Promise<void> {
  ensureDir(getLogsDir())
  const occurredAt = payload.occurredAt ?? new Date().toISOString()
  const line = `[${occurredAt}][${payload.level}][${payload.eventType}] ${payload.message}`
  await appendFile(getLogPath(), `${line}\n`, 'utf-8')
  console.log(line)
}

function registerIpcHandlers(): void {
  ipcMain.handle('settings:load', async () => {
    try {
      return await loadSettings()
    } catch (error) {
      console.error('settings:load failed:', error)
      throw error
    }
  })

  ipcMain.handle('settings:save', async (_event, value: UiSettings) => {
    try {
      const normalized = normalizeSettings(value)
      await saveSettingsAtomic(normalized)
      await writeUiLog({
        level: 'info',
        eventType: 'SYSTEM',
        message: '設定を保存しました。'
      })
      return normalized
    } catch (error) {
      console.error('settings:save failed:', error)
      throw error
    }
  })

  ipcMain.handle('log:write', async (_event, payload: UiLogPayload) => {
    try {
      await writeUiLog(payload)
    } catch (error) {
      console.error('log:write failed:', error)
      throw error
    }
  })

  ipcMain.handle('dialog:select-folder', async () => {
    const focusedWindow = BrowserWindow.getFocusedWindow()
    const result = await dialog.showOpenDialog(focusedWindow ?? undefined, {
      title: 'スキャン対象フォルダを選択',
      properties: ['openDirectory']
    })

    if (result.canceled || result.filePaths.length === 0) {
      return null
    }

    return result.filePaths[0]
  })
}

function createWindow(): void {
  const appIconPath = join(process.cwd(), 'assets', 'icons', 'app.ico')
  const mainWindow = new BrowserWindow({
    width: 1180,
    height: 760,
    minWidth: 960,
    minHeight: 640,
    title: 'ExcelManager',
    icon: existsSync(appIconPath) ? appIconPath : undefined,
    autoHideMenuBar: true,
    show: false,
    webPreferences: {
      preload: join(__dirname, '../preload/index.js'),
      nodeIntegration: false,
      contextIsolation: true,
      sandbox: false
    }
  })
  mainWindow.setMenuBarVisibility(false)

  mainWindow.on('ready-to-show', () => {
    mainWindow.show()
  })

  mainWindow.webContents.setWindowOpenHandler((details) => {
    shell.openExternal(details.url)
    return { action: 'deny' }
  })

  if (is.dev && process.env.ELECTRON_RENDERER_URL) {
    mainWindow.loadURL(process.env.ELECTRON_RENDERER_URL)
  } else {
    mainWindow.loadFile(join(__dirname, '../renderer/index.html'))
  }
}

app.whenReady().then(() => {
  electronApp.setAppUserModelId('com.excelmanager.app')
  Menu.setApplicationMenu(null)
  registerIpcHandlers()

  app.on('browser-window-created', (_, window) => {
    optimizer.watchWindowShortcuts(window)
  })

  void (async () => {
    try {
      await initializeUiLogFile()
      await writeUiLog({ level: 'info', eventType: 'SYSTEM', message: 'UIアプリを起動しました。' })
      await loadSettings()
      createWindow()
    } catch (error) {
      console.error('startup initialization failed:', error)
      createWindow()
    }
  })()

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow()
    }
  })
})

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    void writeUiLog({ level: 'info', eventType: 'SYSTEM', message: 'UIアプリを終了します。' }).catch((error) => {
      console.error('shutdown log failed:', error)
    })
    app.quit()
  }
})
