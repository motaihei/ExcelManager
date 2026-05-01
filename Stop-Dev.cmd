@echo off
setlocal

set "ROOT=%~dp0"
set "API_PORT=8000"
set "BACKEND_TITLE=ExcelManager FastAPI"
set "FRONTEND_TITLE=ExcelManager Electron UI"

echo Stopping ExcelManager development processes ...

taskkill /FI "WINDOWTITLE eq %BACKEND_TITLE%*" /T >nul 2>nul
taskkill /FI "WINDOWTITLE eq %FRONTEND_TITLE%*" /T >nul 2>nul

powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$root = [IO.Path]::GetFullPath('%ROOT%').TrimEnd('\'); $backend = [IO.Path]::Combine($root, 'backend'); $frontend = [IO.Path]::Combine($root, 'frontend'); $port = %API_PORT%; $ids = New-Object 'System.Collections.Generic.HashSet[int]'; $processes = @(Get-CimInstance Win32_Process); Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | ForEach-Object { $ownerPid = [int]$_.OwningProcess; $process = $processes | Where-Object { $_.ProcessId -eq $ownerPid } | Select-Object -First 1; if ($process -and $process.CommandLine -and (($process.CommandLine -like ('*' + $backend + '*')) -or ($process.CommandLine -match 'uvicorn'))) { [void]$ids.Add($ownerPid) } }; $processes | Where-Object { $_.CommandLine -and (($_.CommandLine -like ('*' + $backend + '*') -and $_.CommandLine -match 'uvicorn|python') -or ($_.CommandLine -like ('*' + $frontend + '*') -and $_.CommandLine -match 'npm|node|electron|electron-vite')) } | ForEach-Object { [void]$ids.Add([int]$_.ProcessId) }; foreach ($id in $ids) { try { Stop-Process -Id $id -Force -ErrorAction Stop; Write-Host ('Stopped process ' + $id) } catch { Write-Host ('Skipped process ' + $id + ': ' + $_.Exception.Message) } }"

echo Done.
