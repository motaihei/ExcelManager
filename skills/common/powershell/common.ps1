Set-StrictMode -Version Latest

function Write-Step {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Message
    )

    Write-Host "[STEP] $Message"
}

function Ensure-DirectorySafe {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        New-Item -ItemType Directory -Path $Path -Force | Out-Null
    }
}

function Ensure-CleanDirectory {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    if (Test-Path -LiteralPath $Path) {
        Remove-Item -LiteralPath $Path -Recurse -Force
    }

    New-Item -ItemType Directory -Path $Path -Force | Out-Null
}

function Ensure-CleanDirectoryWithRetry {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path,
        [int]$MaxRetries = 5,
        [int]$WaitSeconds = 2
    )

    if ($MaxRetries -lt 1) {
        throw "MaxRetries must be 1 or greater."
    }

    for ($attempt = 1; $attempt -le $MaxRetries; $attempt++) {
        try {
            Ensure-CleanDirectory -Path $Path
            return
        }
        catch {
            if ($attempt -ge $MaxRetries) {
                throw
            }
            Write-Warning ("Cleanup retry {0}/{1} failed for {2}: {3}" -f $attempt, $MaxRetries, $Path, $_.Exception.Message)
            Start-Sleep -Seconds $WaitSeconds
        }
    }
}

function Wait-SecondsSafe {
    param(
        [Parameter(Mandatory = $true)]
        [int]$Seconds
    )

    Start-Sleep -Seconds $Seconds
}

function Get-ExcelGeneratedRoot {
    param(
        [Parameter(Mandatory = $true)]
        [string]$ProjectRoot
    )

    return (Join-Path $ProjectRoot "skills\excel_test_environment\generated")
}

function Get-UniqueFilePath {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Directory,

        [Parameter(Mandatory = $true)]
        [string]$BaseName,

        [Parameter(Mandatory = $true)]
        [string]$Extension
    )

    $candidate = Join-Path $Directory ($BaseName + $Extension)
    if (-not (Test-Path -LiteralPath $candidate)) {
        return $candidate
    }

    $index = 1
    while ($true) {
        $candidate = Join-Path $Directory ("{0}_{1}{2}" -f $BaseName, $index, $Extension)
        if (-not (Test-Path -LiteralPath $candidate)) {
            return $candidate
        }
        $index++
    }
}

function New-ExcelApplication {
    return (New-Object -ComObject Excel.Application)
}

function Release-ComObjectSafe {
    param(
        [Parameter(Mandatory = $false)]
        [object]$ComObject
    )

    if ($null -ne $ComObject) {
        try {
            [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($ComObject)
        }
        catch {
        }
    }
}

function Stop-ExcelProcessesSafe {
    param(
        [switch]$ForceKill
    )

    $processes = Get-Process -Name EXCEL -ErrorAction SilentlyContinue
    if (-not $processes) {
        return
    }

    foreach ($process in $processes) {
        try {
            if ($ForceKill) {
                Stop-Process -Id $process.Id -Force -ErrorAction Stop
            }
            else {
                Stop-Process -Id $process.Id -ErrorAction Stop
            }
        }
        catch {
            Write-Warning ("Failed to stop EXCEL process id={0}: {1}" -f $process.Id, $_.Exception.Message)
        }
    }
}
