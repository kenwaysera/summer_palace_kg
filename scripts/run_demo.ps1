#requires -Version 5.1
param(
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path $PSScriptRoot -Parent
$Python = "C:\Users\serak\.conda\envs\rag_test1\python.exe"
$LogDir = Join-Path $ProjectRoot "outputs"

if (-not (Test-Path $Python)) {
    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pythonCommand) {
        Write-Error "找不到 rag_test1 的 Python，也未找到 PATH 中的 python。"
        exit 1
    }
    $Python = $pythonCommand.Source
}

if (Test-NetConnection 127.0.0.1 -Port $Port -InformationLevel Quiet -WarningAction SilentlyContinue) {
    Write-Host "演示服务已在运行：http://127.0.0.1:$Port/"
    exit 0
}

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$env:PYTHONIOENCODING = "utf-8"
$stdout = Join-Path $LogDir "demo_server.out.log"
$stderr = Join-Path $LogDir "demo_server.err.log"

Write-Host "正在启动 Web 演示服务（端口 $Port）..."
$process = Start-Process -FilePath $Python `
    -ArgumentList @("-m", "uvicorn", "src.api_server:app", "--host", "127.0.0.1", "--port", "$Port") `
    -WorkingDirectory $ProjectRoot `
    -WindowStyle Hidden `
    -RedirectStandardOutput $stdout `
    -RedirectStandardError $stderr `
    -PassThru

$deadline = (Get-Date).AddSeconds(180)
while ((Get-Date) -lt $deadline) {
    if (Test-NetConnection 127.0.0.1 -Port $Port -InformationLevel Quiet -WarningAction SilentlyContinue) {
        Write-Host "演示服务已就绪（PID $($process.Id)）：http://127.0.0.1:$Port/"
        exit 0
    }
    Start-Sleep -Seconds 3
}

Write-Error "演示服务未在 180 秒内启动。请查看 $stderr"
exit 1
