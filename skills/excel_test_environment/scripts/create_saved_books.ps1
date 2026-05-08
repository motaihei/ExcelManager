param(
    [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path,
    [int]$Count = 10,
    [switch]$OpenAfterCreate
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

. (Join-Path $PSScriptRoot "..\..\common\powershell\common.ps1")

Write-Step "Preparing saved_books directory"
$generatedRoot = Get-ExcelGeneratedRoot -ProjectRoot $ProjectRoot
$outputDir = Join-Path $generatedRoot "saved_books"
Ensure-DirectorySafe -Path $generatedRoot
Ensure-CleanDirectory -Path $outputDir

$excel = $null
try {
    Write-Step "Creating saved Excel books"
    $excel = New-ExcelApplication
    $excel.Visible = $false
    $excel.DisplayAlerts = $false

    for ($i = 1; $i -le $Count; $i++) {
        $workbook = $excel.Workbooks.Add()
        $sheet = $null
        try {
            $sheet = $workbook.Worksheets.Item(1)

            $baseName = "saved_book_{0:D3}" -f $i
            $path = Get-UniqueFilePath -Directory $outputDir -BaseName $baseName -Extension ".xlsx"

            $workbook.SaveAs($path)
            Write-Host ("[Created] {0}" -f $path)
        }
        finally {
            try {
                $workbook.Close($true)
            }
            catch {
            }

            if ($null -ne $sheet) {
                Release-ComObjectSafe -ComObject $sheet
            }
            Release-ComObjectSafe -ComObject $workbook
        }
    }
}
finally {
    if ($null -ne $excel) {
        try {
            $excel.Quit()
        }
        catch {
        }
        Release-ComObjectSafe -ComObject $excel
    }

    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}

if ($OpenAfterCreate) {
    Write-Step "Opening created books"
    Get-ChildItem -LiteralPath $outputDir -Filter *.xlsx | Sort-Object Name | ForEach-Object {
        Start-Process -FilePath "excel.exe" -ArgumentList @($_.FullName) | Out-Null
        Start-Sleep -Milliseconds 300
    }
}

Write-Step "Completed"
Write-Host ("OutputDir: {0}" -f $outputDir)