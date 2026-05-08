$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = Resolve-Path (Join-Path $scriptDir "..")
$backendBuildScript = Join-Path $repoRoot "backend\scripts\build_backend_exe.ps1"
$frontendRoot = Join-Path $repoRoot "frontend"

& $backendBuildScript

Push-Location $frontendRoot
try {
    npm run build
    npm run build:win
}
finally {
    Pop-Location
}
