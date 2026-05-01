@echo off
setlocal

rem ========================================
rem Repomix export script
rem Output example:
rem   excel-manager.repomix.20260501-154230.md
rem ========================================

set "PROJECT_NAME=excel-manager"

rem 日時を PowerShell で安全に取得
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"') do set "TIMESTAMP=%%i"

set "OUTPUT_FILE=%PROJECT_NAME%.repomix.%TIMESTAMP%.md"

echo Repomix output file:
echo   %OUTPUT_FILE%
echo.

npx repomix -o "%OUTPUT_FILE%" --style markdown

if errorlevel 1 (
    echo.
    echo Repomix export failed.
    exit /b 1
)

echo.
echo Repomix export completed:
echo   %OUTPUT_FILE%

endlocal