@echo off
setlocal

set "ROOT=%~dp0"
set "BACKEND_DIR=%ROOT%backend"
set "FRONTEND_DIR=%ROOT%frontend"
set "API_HOST=127.0.0.1"
set "API_PORT=8000"
set "API_URL=http://%API_HOST%:%API_PORT%"

if not exist "%BACKEND_DIR%\pyproject.toml" (
  echo Backend project was not found: "%BACKEND_DIR%"
  exit /b 1
)

if not exist "%FRONTEND_DIR%\package.json" (
  echo Frontend project was not found: "%FRONTEND_DIR%"
  exit /b 1
)

powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$port = %API_PORT%; $connection = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1; if ($connection) { $ownerPid = [int]$connection.OwningProcess; $process = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $ownerPid) -ErrorAction SilentlyContinue; Write-Host ('Port ' + $port + ' is already in use by PID ' + $ownerPid + '.'); if ($process) { Write-Host ('Process: ' + $process.Name); Write-Host ('CommandLine: ' + $process.CommandLine) }; if ($process -and $process.Name -ieq 'excel-manager-api.exe') { Write-Host 'The packaged ExcelManager backend appears to be still running.'; Write-Host ('Stop it before development startup: Stop-Process -Id ' + $ownerPid + ' -Force') } else { Write-Host ('Check the owner process before starting development API: Get-Process -Id ' + $ownerPid) }; exit 1 }; exit 0"
if %ERRORLEVEL% NEQ 0 (
  pause
  exit /b 1
)

where uv >nul 2>nul
if %ERRORLEVEL% EQU 0 (
  set "BACKEND_COMMAND=uv run uvicorn --app-dir src excel_manager.main:app --host %API_HOST% --port %API_PORT% --reload"
) else if exist "%BACKEND_DIR%\.venv\Scripts\python.exe" (
  set "BACKEND_COMMAND=""%BACKEND_DIR%\.venv\Scripts\python.exe"" -m uvicorn --app-dir src excel_manager.main:app --host %API_HOST% --port %API_PORT% --reload"
) else (
  set "BACKEND_COMMAND=python -m uvicorn --app-dir src excel_manager.main:app --host %API_HOST% --port %API_PORT% --reload"
)

echo Starting FastAPI server at %API_URL% ...
start "ExcelManager FastAPI" /D "%BACKEND_DIR%" cmd /k "%BACKEND_COMMAND%"

echo Waiting for FastAPI server ...
powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$hostName = '%API_HOST%'; $port = %API_PORT%; $deadline = (Get-Date).AddSeconds(60); do { $client = [Net.Sockets.TcpClient]::new(); try { $connect = $client.BeginConnect($hostName, $port, $null, $null); if ($connect.AsyncWaitHandle.WaitOne(1000) -and $client.Connected) { $client.EndConnect($connect); exit 0 } } catch { } finally { $client.Close() }; Start-Sleep -Seconds 1 } while ((Get-Date) -lt $deadline); exit 1"
if %ERRORLEVEL% NEQ 0 (
  echo FastAPI server did not respond within 60 seconds.
  echo Check the "ExcelManager FastAPI" window for details.
  pause
  exit /b 1
)

echo Starting Electron UI ...
start "ExcelManager Electron UI" /D "%FRONTEND_DIR%" cmd /k "set VITE_API_BASE_URL=%API_URL%&& chcp 65001 >nul&& npm run dev"
