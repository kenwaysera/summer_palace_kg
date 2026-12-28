#requires -Version 5.1
param(
    [int]$Port = 3000
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path $PSScriptRoot -Parent
$WorkspaceRoot = Split-Path $ProjectRoot -Parent
$ToolDir = Join-Path $WorkspaceRoot "tools\one-api"
$Exe = Join-Path $ToolDir "one-api.exe"
$CacheDir = Join-Path $WorkspaceRoot "tools\tiktoken-cache"
$LogDir = Join-Path $ToolDir "logs"

if (-not (Test-Path $Exe)) {
    Write-Error "找不到 one-api：$Exe"
    exit 1
}

if (Test-NetConnection 127.0.0.1 -Port $Port -InformationLevel Quiet -WarningAction SilentlyContinue) {
    Write-Host "one-api 已在运行：http://127.0.0.1:$Port"
    exit 0
}

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$env:TIKTOKEN_CACHE_DIR = $CacheDir
$stdout = Join-Path $LogDir "console.out.log"
$stderr = Join-Path $LogDir "console.err.log"

Write-Host "正在启动 one-api（端口 $Port）..."
$process = Start-Process -FilePath $Exe `
    -ArgumentList @("--port", "$Port", "--log-dir", "logs") `
    -WorkingDirectory $ToolDir `
    -WindowStyle Hidden `
    -RedirectStandardOutput $stdout `
    -RedirectStandardError $stderr `
    -PassThru

$deadline = (Get-Date).AddSeconds(90)
while ((Get-Date) -lt $deadline) {
    if (Test-NetConnection 127.0.0.1 -Port $Port -InformationLevel Quiet -WarningAction SilentlyContinue) {
        Write-Host "one-api 已就绪（PID $($process.Id)）：http://127.0.0.1:$Port"
        exit 0
    }
    Start-Sleep -Seconds 2
}

Write-Error "one-api 未在 90 秒内启动。请查看 $stderr"
exit 1
