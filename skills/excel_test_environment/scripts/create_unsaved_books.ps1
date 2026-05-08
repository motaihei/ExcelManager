param(
    [int]$Count = 3
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

. (Join-Path $PSScriptRoot "..\..\common\powershell\common.ps1")

Write-Step "Opening unsaved books"
$excel = New-ExcelApplication
$excel.Visible = $true
$excel.DisplayAlerts = $false

for ($i = 1; $i -le $Count; $i++) {
    $workbook = $excel.Workbooks.Add()
    $sheet = $workbook.Worksheets.Item(1)
    $sheet.Cells.Item(1, 1).Value2 = "Unsaved workbook"
    $sheet.Cells.Item(2, 1).Value2 = "Index"
    $sheet.Cells.Item(2, 2).Value2 = $i
    Write-Host ("[Opened] Unsaved workbook #{0}" -f $i)
}

Write-Step "Completed"
Write-Host "Excel was left open intentionally."
