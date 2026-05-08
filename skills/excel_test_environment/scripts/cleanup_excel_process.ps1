param(
    [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path,
    [switch]$KillExcel,
    [switch]$ForceKillExcel,
    [int]$CleanupMaxRetries = 6,
    [int]$CleanupWaitSeconds = 2
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

. (Join-Path $PSScriptRoot "..\..\common\powershell\common.ps1")

if ($KillExcel) {
    Write-Step "Stopping Excel processes"
    Stop-ExcelProcessesSafe -ForceKill:$ForceKillExcel
    Wait-SecondsSafe -Seconds 2
}

$generatedRoot = Get-ExcelGeneratedRoot -ProjectRoot $ProjectRoot

if (Test-Path -LiteralPath $generatedRoot) {
    Write-Step ("Removing generated skill files with retry (max={0}, wait={1}s)" -f $CleanupMaxRetries, $CleanupWaitSeconds)
    $removed = $false
    for ($attempt = 1; $attempt -le $CleanupMaxRetries; $attempt++) {
        try {
            Remove-Item -LiteralPath $generatedRoot -Recurse -Force
            $removed = $true
            break
        }
        catch {
            if ($attempt -ge $CleanupMaxRetries) {
                throw
            }
            Write-Warning ("Cleanup retry {0}/{1} failed for {2}: {3}" -f $attempt, $CleanupMaxRetries, $generatedRoot, $_.Exception.Message)
            Wait-SecondsSafe -Seconds $CleanupWaitSeconds
        }
    }

    if ($removed) {
        Write-Host ("[Removed] {0}" -f $generatedRoot)
    }
}
else {
    Write-Host ("[Skip] Generated folder not found: {0}" -f $generatedRoot)
}

Write-Step "Completed"
