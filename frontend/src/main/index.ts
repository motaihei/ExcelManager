import { app, BrowserWindow, Menu, dialog, ipcMain, shell } from 'electron'
import { type ChildProcess, execFile, spawn } from 'node:child_process'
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

const backendHealthUrl = 'http://127.0.0.1:8000/health'
const backendStartupTimeoutMs = 30_000
const backendHealthPollIntervalMs = 500
const backendShutdownTimeoutMs = 5_000
let backendProcess: ChildProcess | null = null
let isQuitting = false
let backendShutdownCompleted = false

function getRuntimeRoot(): string {
  return is.dev ? process.cwd() : app.getPath('userData')
}

function getConfigDir(): string {
  return join(getRuntimeRoot(), 'config')
}

function getLogsDir(): string {
  return join(getRuntimeRoot(), 'logs')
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

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, ms)
  })
}

function getBackendExePath(): string {
  return join(process.resourcesPath, 'backend', 'excel-manager-api.exe')
}

function getAppIconPath(): string | undefined {
  const iconCandidates = is.dev
    ? [join(process.cwd(), 'assets', 'icons', 'app.ico')]
    : [
        join(process.resourcesPath, 'icons', 'app.ico'),
        join(process.resourcesPath, 'assets', 'icons', 'app.ico')
      ]

  return iconCandidates.find((iconPath) => existsSync(iconPath))
}

function execFileAsync(
  file: string,
  args: string[],
  env?: NodeJS.ProcessEnv
): Promise<{ stdout: string; stderr: string }> {
  return new Promise((resolve, reject) => {
    execFile(file, args, { env, windowsHide: true }, (error, stdout, stderr) => {
      if (error) {
        reject(error)
        return
      }
      resolve({ stdout, stderr })
    })
  })
}

function normalizeWindowsPath(value: string): string {
  return value.replace(/\//g, '\\').toLowerCase()
}

async function cleanupStalePackagedBackends(backendExePath: string): Promise<void> {
  if (is.dev || process.platform !== 'win32') {
    return
  }

  const script = `
$target = [IO.Path]::GetFullPath($env:EXCEL_MANAGER_BACKEND_EXE)
$currentParent = [int]$env:EXCEL_MANAGER_PARENT_PID
$processes = @(Get-CimInstance Win32_Process)
$targets = $processes | Where-Object {
  $_.Name -ieq 'excel-manager-api.exe' -and
  $_.ExecutablePath -and
  ([IO.Path]::GetFullPath($_.ExecutablePath) -ieq $target)
}
foreach ($process in $targets) {
  if ([int]$process.ProcessId -eq $currentParent) {
    continue
  }
  $parentPid = [int]$process.ParentProcessId
  $parent = $processes | Where-Object { [int]$_.ProcessId -eq $parentPid } | Select-Object -First 1
  $parentLooksAlive = $false
  if ($parent -and $parent.Name) {
    $parentName = [string]$parent.Name
    $parentCommandLine = [string]$parent.CommandLine
    $parentLooksAlive = ($parentName -ieq 'ExcelManager.exe') -or (($parentName -ieq 'electron.exe') -and ($parentCommandLine -like '*ExcelManager*'))
  }
  if (-not $parentLooksAlive) {
    Stop-Process -Id ([int]$process.ProcessId) -Force
    Write-Output ('Stopped stale backend process ' + $process.ProcessId)
  }
}
`

  try {
    await execFileAsync('powershell.exe', [
      '-NoLogo',
      '-NoProfile',
      '-ExecutionPolicy',
      'Bypass',
      '-Command',
      script
    ], {
      ...process.env,
      EXCEL_MANAGER_BACKEND_EXE: backendExePath,
      EXCEL_MANAGER_PARENT_PID: String(process.pid)
    })
  } catch (error) {
    console.error('stale backend cleanup failed:', error)
  }
}

async function waitForBackendExit(processToWait: ChildProcess, timeoutMs: number): Promise<void> {
  if (processToWait.killed || processToWait.exitCode !== null) {
    return
  }

  await new Promise<void>((resolve) => {
    const timeout = setTimeout(resolve, timeoutMs)
    processToWait.once('exit', () => {
      clearTimeout(timeout)
      resolve()
    })
  })
}

async function stopBackendProcess(): Promise<void> {
  if (!backendProcess || backendProcess.killed) {
    backendProcess = null
    backendShutdownCompleted = true
    return
  }

  const processToStop = backendProcess
  backendProcess.kill()
  await waitForBackendExit(processToStop, backendShutdownTimeoutMs)
  backendProcess = null
  backendShutdownCompleted = true
}

async function waitForBackendHealth(): Promise<void> {
  const startedAt = Date.now()
  while (Date.now() - startedAt < backendStartupTimeoutMs) {
    if (!backendProcess) {
      throw new Error('Backend process exited before becoming healthy.')
    }

    try {
      const response = await fetch(backendHealthUrl, {
        signal: AbortSignal.timeout(2_000)
      })
      if (response.ok && backendProcess) {
        return
      }
    } catch {
      // Backend is still starting.
    }

    await sleep(backendHealthPollIntervalMs)
  }

  throw new Error(`Backend health check timed out: ${backendHealthUrl}`)
}

async function startPackagedBackend(): Promise<void> {
  if (is.dev || backendProcess) {
    return
  }

  const backendExePath = getBackendExePath()
  if (!existsSync(backendExePath)) {
    throw new Error(`Backend executable was not found: ${backendExePath}`)
  }

  await cleanupStalePackagedBackends(backendExePath)

  const appDataRoot = app.getPath('userData')
  ensureDir(appDataRoot)
  backendShutdownCompleted = false

  backendProcess = spawn(backendExePath, [], {
    cwd: appDataRoot,
    detached: false,
    stdio: 'ignore',
    windowsHide: true,
    env: {
      ...process.env,
      EXCEL_MANAGER_APP_DATA_DIR: appDataRoot,
      EXCEL_MANAGER_BACKEND_EXE: backendExePath,
      EXCEL_MANAGER_PARENT_PID: String(process.pid),
      ALLOWED_ORIGINS: process.env.ALLOWED_ORIGINS ?? 'http://localhost:5173,http://127.0.0.1:5173,file://,null'
    }
  })

  console.log(`started backend process: pid=${backendProcess.pid ?? 'unknown'} path=${normalizeWindowsPath(backendExePath)}`)

  backendProcess.once('exit', (code, signal) => {
    backendProcess = null
    backendShutdownCompleted = true
    if (!isQuitting) {
      console.error(`backend process exited unexpectedly: code=${code ?? 'null'} signal=${signal ?? 'null'}`)
    }
  })

  await waitForBackendHealth()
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
  const appIconPath = getAppIconPath()
  const mainWindow = new BrowserWindow({
    width: 1180,
    height: 760,
    minWidth: 960,
    minHeight: 640,
    title: 'ExcelManager',
    icon: appIconPath,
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
      await startPackagedBackend()
      createWindow()
    } catch (error) {
      console.error('startup initialization failed:', error)
      if (is.dev) {
        createWindow()
        return
      }

      const detail = error instanceof Error ? error.message : String(error)
      dialog.showErrorBox('ExcelManager backend 起動失敗', `backend を起動できませんでした。\n\n${detail}`)
      void stopBackendProcess()
      app.quit()
    }
  })()

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      void (async () => {
        try {
          await startPackagedBackend()
          createWindow()
        } catch (error) {
          const detail = error instanceof Error ? error.message : String(error)
          dialog.showErrorBox('ExcelManager backend 起動失敗', `backend を起動できませんでした。\n\n${detail}`)
          void stopBackendProcess()
          app.quit()
        }
      })()
    }
  })
})

app.on('before-quit', (event) => {
  isQuitting = true
  if (backendProcess && !backendShutdownCompleted) {
    event.preventDefault()
    void (async () => {
      await stopBackendProcess()
      app.quit()
    })()
  }
})

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    void writeUiLog({ level: 'info', eventType: 'SYSTEM', message: 'UIアプリを終了します。' }).catch((error) => {
      console.error('shutdown log failed:', error)
    })
    app.quit()
  }
})
