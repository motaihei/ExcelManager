param(
    [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path,
    [int]$InstanceCount = 2,
    [int]$BooksPerInstance = 5,
    [int]$CleanupMaxRetries = 6,
    [int]$CleanupWaitSeconds = 2,
    [int]$PostQuitWaitSeconds = 2
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

. (Join-Path $PSScriptRoot "..\..\common\powershell\common.ps1")

if ($InstanceCount -lt 1) {
    throw "InstanceCount must be 1 or greater."
}

if ($BooksPerInstance -lt 1) {
    throw "BooksPerInstance must be 1 or greater."
}

$generatedRoot = Get-ExcelGeneratedRoot -ProjectRoot $ProjectRoot
$outputDir = Join-Path $generatedRoot "multi_instance_books"
Ensure-DirectorySafe -Path $generatedRoot
Write-Step ("Preparing output directory with retry (max={0}, wait={1}s)" -f $CleanupMaxRetries, $CleanupWaitSeconds)
Ensure-CleanDirectoryWithRetry -Path $outputDir -MaxRetries $CleanupMaxRetries -WaitSeconds $CleanupWaitSeconds
Write-Host ("[CleanupSuccess] {0}" -f $outputDir)

$excel = $null
$createdFiles = New-Object System.Collections.Generic.List[string]

try {
    Write-Step "Creating workbook files for multi-instance test"
    $excel = New-ExcelApplication
    $excel.Visible = $false
    $excel.DisplayAlerts = $false

    for ($instance = 1; $instance -le $InstanceCount; $instance++) {
        for ($index = 1; $index -le $BooksPerInstance; $index++) {
            $workbook = $null
            $sheet = $null
            $workbook = $excel.Workbooks.Add()
            try {
                $sheet = $workbook.Worksheets.Item(1)
                $sheet.Cells.Item(1, 1).Value2 = "Multi-instance workbook"
                $sheet.Cells.Item(2, 1).Value2 = "Instance"
                $sheet.Cells.Item(2, 2).Value2 = $instance
                $sheet.Cells.Item(3, 1).Value2 = "IndexInInstance"
                $sheet.Cells.Item(3, 2).Value2 = $index

                $fileName = "instance_{0:D2}_book_{1:D2}.xlsx" -f $instance, $index
                $path = Join-Path $outputDir $fileName
                $workbook.SaveAs($path)
                $createdFiles.Add($path)
                Write-Host ("[Created] {0}" -f $path)
            }
            finally {
                if ($null -ne $workbook) {
                    $workbook.Close($true)
                }
                Release-ComObjectSafe -ComObject $sheet
                Release-ComObjectSafe -ComObject $workbook
            }
        }
    }
}
finally {
    if ($null -ne $excel) {
        $excel.Quit()
        Release-ComObjectSafe -ComObject $excel
    }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
    Wait-SecondsSafe -Seconds $PostQuitWaitSeconds
}

Write-Step "Launching Excel instances"
for ($instance = 1; $instance -le $InstanceCount; $instance++) {
    $prefix = "instance_{0:D2}_" -f $instance
    $filesForInstance = @($createdFiles | Where-Object { [System.IO.Path]::GetFileName($_).StartsWith($prefix) })
    if ($filesForInstance.Count -eq 0) {
        continue
    }

    $args = @("/x") + $filesForInstance
    Start-Process -FilePath "excel.exe" -ArgumentList $args | Out-Null
    Write-Host ("[Launched] Excel instance #{0} with {1} books" -f $instance, $filesForInstance.Count)
    Start-Sleep -Seconds 2
}

Write-Step "Completed"
Write-Host ("OutputDir: {0}" -f $outputDir)
