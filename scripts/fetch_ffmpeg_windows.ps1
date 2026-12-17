#requires -Version 5.1
<#
.SYNOPSIS
  gyan.dev ffmpeg-release-essentials.zip 에서 ffmpeg.exe / ffprobe.exe 만 추출해 installer/ffmpeg-bin 에 둔다.
  PyInstaller onefile 번들에 포함되며, 런타임에는 sys._MEIPASS 에서 찾는다 (bpe.core.ffmpeg_paths).

  gyan.dev 가 503 등으로 죽어 있으면(2026-12-11·12-17 릴리즈 실패) 몇 번 다시 시도한 뒤,
  GitHub BtbN/FFmpeg-Builds 의 최신 정식판(ffmpeg-n<버전>-latest-win64-gpl-<버전>.zip)으로 받는다.
  BtbN gpl 판에도 zscale 에 필요한 libzimg 가 들어 있다.
#>
param(
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
# Windows PowerShell 5.1 은 진행 표시 때문에 큰 파일 받기가 매우 느려진다
$ProgressPreference = 'SilentlyContinue'

if ($env:OS -ne 'Windows_NT') {
    Write-Host 'fetch_ffmpeg_windows: Windows 가 아니면 건너뜁니다.'
    exit 0
}

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$DestDir = Join-Path $RepoRoot 'installer\ffmpeg-bin'
$FfOut = Join-Path $DestDir 'ffmpeg.exe'
$FpOut = Join-Path $DestDir 'ffprobe.exe'

New-Item -ItemType Directory -Force -Path $DestDir | Out-Null

if ((-not $Force) -and (Test-Path -LiteralPath $FfOut) -and (Test-Path -LiteralPath $FpOut)) {
    Write-Host "FFmpeg 이미 있음: $DestDir"
    exit 0
}

$PrimaryUrl = 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip'
$PrimaryTries = 3
$RetryDelaySec = 15

function Get-BtbNReleaseZipUrl {
    <# BtbN 최신 릴리즈에서 가장 높은 정식 버전의 win64 gpl(정적) zip 주소를 고른다. #>
    $headers = @{ 'User-Agent' = 'bpe-build' }
    $token = $env:GH_TOKEN
    if (-not $token) { $token = $env:GITHUB_TOKEN }
    if ($token) { $headers['Authorization'] = "Bearer $token" }

    $rel = Invoke-RestMethod -Uri 'https://api.github.com/repos/BtbN/FFmpeg-Builds/releases/latest' `
        -Headers $headers -UseBasicParsing
    $pattern = '^ffmpeg-n(\d+(?:\.\d+)*)-latest-win64-gpl-\d+(?:\.\d+)*\.zip$'
    $best = $null
    foreach ($a in @($rel.assets)) {
        if ($a.name -notmatch $pattern) { continue }
        $v = $Matches[1]
        if ($v -notmatch '\.') { $v = "$v.0" }
        $ver = [version]$v
        if ((-not $best) -or ($ver -gt $best.Ver)) {
            $best = [pscustomobject]@{ Ver = $ver; Url = $a.browser_download_url; Name = $a.name }
        }
    }
    if (-not $best) {
        throw 'BtbN 릴리즈에서 ffmpeg-n*-latest-win64-gpl-*.zip 을 찾지 못했습니다.'
    }
    Write-Host "예비 FFmpeg 선택: $($best.Name)"
    return $best.Url
}

function Save-Zip([string]$Url, [string]$OutPath) {
    Write-Host "다운로드: $Url"
    Invoke-WebRequest -Uri $Url -OutFile $OutPath -UseBasicParsing
}

$TmpRoot = Join-Path ([System.IO.Path]::GetTempPath()) ('bpe-ff-' + [guid]::NewGuid().ToString('n'))
$ZipPath = Join-Path $TmpRoot 'ffmpeg.zip'

New-Item -ItemType Directory -Force -Path $TmpRoot | Out-Null
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

    $ok = $false
    for ($i = 1; $i -le $PrimaryTries; $i++) {
        try {
            Save-Zip $PrimaryUrl $ZipPath
            $ok = $true
            break
        }
        catch {
            Write-Warning "gyan.dev 받기 실패 ($i/$PrimaryTries): $($_.Exception.Message)"
            if ($i -lt $PrimaryTries) { Start-Sleep -Seconds $RetryDelaySec }
        }
    }
    if (-not $ok) {
        Write-Warning 'gyan.dev 를 쓸 수 없어 GitHub BtbN 예비 빌드로 받습니다.'
        Save-Zip (Get-BtbNReleaseZipUrl) $ZipPath
    }

    Write-Host '압축 해제...'
    $Extract = Join-Path $TmpRoot 'x'
    Expand-Archive -LiteralPath $ZipPath -DestinationPath $Extract -Force

    $FfSrc = Get-ChildItem -Path $Extract -Filter ffmpeg.exe -Recurse -File -ErrorAction SilentlyContinue |
        Select-Object -First 1
    $FpSrc = Get-ChildItem -Path $Extract -Filter ffprobe.exe -Recurse -File -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if (-not $FfSrc -or -not $FpSrc) {
        throw '압축 안에서 ffmpeg.exe / ffprobe.exe 를 찾지 못했습니다.'
    }

    Copy-Item -LiteralPath $FfSrc.FullName -Destination $FfOut -Force
    Copy-Item -LiteralPath $FpSrc.FullName -Destination $FpOut -Force
    Write-Host "복사 완료: $FfOut"
}
finally {
    Remove-Item -LiteralPath $TmpRoot -Recurse -Force -ErrorAction SilentlyContinue
}
