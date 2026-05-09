param(
    [string]$Version
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = Resolve-Path (Join-Path $scriptDir "..")
$frontendRoot = Join-Path $repoRoot "frontend"
$frontendPackageJson = Join-Path $frontendRoot "package.json"
$frontendReleaseDir = Join-Path $frontendRoot "release"
$winUnpackedDir = Join-Path $frontendReleaseDir "win-unpacked"
$guidePath = Join-Path $repoRoot "docs\distribution_startup_guide.md"
$releaseAssetsRoot = Join-Path $repoRoot "release-assets"

function Remove-DirectoryWithRetry {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    $maxAttempts = 5
    for ($attempt = 1; $attempt -le $maxAttempts; $attempt++) {
        try {
            Remove-Item -LiteralPath $Path -Recurse -Force
            return
        }
        catch {
            if ($attempt -eq $maxAttempts) {
                throw
            }

            Start-Sleep -Milliseconds 500
        }
    }
}

if ([string]::IsNullOrWhiteSpace($Version)) {
    if (-not (Test-Path $frontendPackageJson)) {
        throw "frontend\package.json が見つからないため Version を自動判定できません。-Version を指定してください。"
    }

    $packageJson = Get-Content -Path $frontendPackageJson -Raw | ConvertFrom-Json
    if ([string]::IsNullOrWhiteSpace($packageJson.version)) {
        throw "frontend\package.json に version がないため Version を自動判定できません。-Version を指定してください。"
    }

    $Version = "v$($packageJson.version)"
}

if (-not (Test-Path $frontendReleaseDir)) {
    throw "必須成果物ディレクトリ frontend\release が見つかりません。先に .\scripts\build_release.ps1 を実行してください。"
}

$installer = Get-ChildItem -Path $frontendReleaseDir -File -Filter "ExcelManager Setup *.exe" |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1

if ($null -eq $installer) {
    throw "必須成果物であるインストーラー exe が frontend\release に見つかりません。先に .\scripts\build_release.ps1 を実行してください。"
}

$outputDir = Join-Path $releaseAssetsRoot $Version

if (-not (Test-Path $releaseAssetsRoot)) {
    New-Item -Path $releaseAssetsRoot -ItemType Directory | Out-Null
}

$resolvedReleaseAssetsRoot = Resolve-Path $releaseAssetsRoot
$outputParent = Split-Path -Parent $outputDir

if ((Resolve-Path $outputParent).Path -ne $resolvedReleaseAssetsRoot.Path) {
    throw "削除対象の親ディレクトリが release-assets ではありません: $outputDir"
}

if (Test-Path $outputDir) {
    $resolvedOutputDir = Resolve-Path $outputDir
    $rootWithSeparator = $resolvedReleaseAssetsRoot.Path.TrimEnd('\') + '\'

    if (-not $resolvedOutputDir.Path.StartsWith($rootWithSeparator, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "削除対象が release-assets 配下ではありません: $($resolvedOutputDir.Path)"
    }

    Remove-DirectoryWithRetry -Path $resolvedOutputDir.Path
}

New-Item -Path $outputDir -ItemType Directory | Out-Null

$installerOutputPath = Join-Path $outputDir "ExcelManager-Setup-$Version.exe"
Copy-Item -Path $installer.FullName -Destination $installerOutputPath -Force

if (Test-Path $winUnpackedDir) {
    $portableZipPath = Join-Path $outputDir "ExcelManager-win-unpacked-$Version.zip"
    Compress-Archive -Path (Join-Path $winUnpackedDir "*") -DestinationPath $portableZipPath -Force
}
else {
    Write-Warning "frontend\release\win-unpacked が見つからないため、ポータブル確認用 zip は作成しません。"
}

if (Test-Path $guidePath) {
    Copy-Item -Path $guidePath -Destination (Join-Path $outputDir "distribution_startup_guide.md") -Force
}
else {
    Write-Warning "docs\distribution_startup_guide.md が見つからないため、配布ガイドはコピーしません。"
}

Write-Host "GitHub Release assets prepared:"
Write-Host $outputDir
Get-ChildItem -Path $outputDir -File | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize
