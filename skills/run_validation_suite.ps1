param(
    [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
    [switch]$ForceKillExcel
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$cleanupScript = Join-Path $ProjectRoot "skills\excel_test_environment\scripts\cleanup_excel_process.ps1"
$createSavedScript = Join-Path $ProjectRoot "skills\excel_test_environment\scripts\create_saved_books.ps1"
$createMultiScript = Join-Path $ProjectRoot "skills\excel_test_environment\scripts\create_multi_instance.ps1"
$backendDir = Join-Path $ProjectRoot "backend"
$compareScript = "..\skills\workbook_enumeration\scripts\compare_enum_results.py"
$dumpScript = "..\skills\workbook_enumeration\scripts\dump_enumeration_snapshot.py"

function Invoke-Step {
    param(
        [int]$StepNumber,
        [string]$StepName,
        [scriptblock]$Action
    )

    Write-Host ("[STEP {0}] {1}" -f $StepNumber, $StepName)
    try {
        & $Action
        Write-Host ("[STEP {0}] SUCCESS" -f $StepNumber)
    }
    catch {
        Write-Error ("[STEP {0}] FAILED: {1}" -f $StepNumber, $_.Exception.Message)
        exit 1
    }
}

function Invoke-UvPython {
    param(
        [string]$ScriptPath
    )

    Push-Location $backendDir
    try {
        $output = & uv run python $ScriptPath
        if ($LASTEXITCODE -ne 0) {
            throw "uv run failed for $ScriptPath"
        }
        return $output
    }
    finally {
        Pop-Location
    }
}

Invoke-Step -StepNumber 1 -StepName "cleanup_excel_process.ps1 -KillExcel" -Action {
    if ($ForceKillExcel) {
        & powershell -ExecutionPolicy Bypass -File $cleanupScript -KillExcel -ForceKillExcel
    }
    else {
        & powershell -ExecutionPolicy Bypass -File $cleanupScript -KillExcel
    }
    if ($LASTEXITCODE -ne 0) {
        throw "cleanup script returned non-zero exit code"
    }
}

Invoke-Step -StepNumber 2 -StepName "create_saved_books.ps1 -OpenAfterCreate" -Action {
    & powershell -ExecutionPolicy Bypass -File $createSavedScript -OpenAfterCreate
    if ($LASTEXITCODE -ne 0) {
        throw "create_saved_books script returned non-zero exit code"
    }
}

Invoke-Step -StepNumber 3 -StepName "create_multi_instance.ps1" -Action {
    & powershell -ExecutionPolicy Bypass -File $createMultiScript
    if ($LASTEXITCODE -ne 0) {
        throw "create_multi_instance script returned non-zero exit code"
    }
}

$compareJsonText = $null
Invoke-Step -StepNumber 4 -StepName "compare_enum_results.py" -Action {
    $script:compareJsonText = Invoke-UvPython -ScriptPath $compareScript
}

$dumpJsonText = $null
Invoke-Step -StepNumber 5 -StepName "dump_enumeration_snapshot.py" -Action {
    $script:dumpJsonText = Invoke-UvPython -ScriptPath $dumpScript
}

$compareData = ($compareJsonText -join [Environment]::NewLine) | ConvertFrom-Json
$dumpData = ($dumpJsonText -join [Environment]::NewLine) | ConvertFrom-Json

Write-Host "[SUMMARY]"
Write-Host ("COM count: {0}" -f $compareData.comparison.com_count)
Write-Host ("ROT count: {0}" -f $compareData.comparison.rot_count)
Write-Host ("Dump path: {0}" -f $dumpData.dump_path)
