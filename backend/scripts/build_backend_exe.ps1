$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendRoot = Resolve-Path (Join-Path $scriptDir "..")
$distDir = Join-Path $backendRoot "dist"
$buildDir = Join-Path $backendRoot "build"
$specFile = Join-Path $backendRoot "excel-manager-api.spec"
$entryPoint = Join-Path $backendRoot "src\excel_manager\server.py"
$exePath = Join-Path $distDir "excel-manager-api.exe"

Push-Location $backendRoot
try {
    if (Test-Path $distDir) {
        Remove-Item -LiteralPath $distDir -Recurse -Force
    }
    if (Test-Path $buildDir) {
        Remove-Item -LiteralPath $buildDir -Recurse -Force
    }
    if (Test-Path $specFile) {
        Remove-Item -LiteralPath $specFile -Force
    }

    uv run pyinstaller `
        --onefile `
        --name excel-manager-api `
        --hidden-import excel_manager.main `
        --collect-submodules uvicorn `
        --collect-submodules fastapi `
        $entryPoint

    if (-not (Test-Path $exePath)) {
        throw "Backend exe was not created: $exePath"
    }

    Write-Host "Backend exe created: $exePath"
}
finally {
    Pop-Location
}
