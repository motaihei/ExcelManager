@echo off
setlocal

set "ROOT=%~dp0"
set "BACKEND_DIR=%ROOT%backend"
set "FRONTEND_DIR=%ROOT%frontend"
set "API_HOST=localhost"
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
powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$url = '%API_URL%/'; $deadline = (Get-Date).AddSeconds(30); do { try { $response = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2; if ($response.StatusCode -lt 500) { exit 0 } } catch { Start-Sleep -Seconds 1 } } while ((Get-Date) -lt $deadline); exit 1"
if %ERRORLEVEL% NEQ 0 (
  echo FastAPI server did not respond within 30 seconds.
  echo Check the "ExcelManager FastAPI" window for details.
  exit /b 1
)

echo Starting Electron UI ...
cd /d "%FRONTEND_DIR%"
title ExcelManager Electron UI
set "VITE_API_BASE_URL=%API_URL%"
chcp 65001 >nul
set "npm_config_script_shell=C:\Program Files\PowerShell\7\pwsh.exe"
"C:\Program Files\PowerShell\7\pwsh.exe" -NoLogo -NoProfile -Command "[Console]::InputEncoding=[System.Text.UTF8Encoding]::new($false); [Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false); $OutputEncoding=[Console]::OutputEncoding; npm run dev"
