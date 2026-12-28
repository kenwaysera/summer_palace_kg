#requires -Version 5.1
$ErrorActionPreference = "Stop"

Write-Host "========== 启动颐和园伴游演示服务 =========="
& (Join-Path $PSScriptRoot "run_oneapi.ps1")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& (Join-Path $PSScriptRoot "run_neo4j.ps1")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& (Join-Path $PSScriptRoot "run_demo.ps1")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "全部服务已启动："
Write-Host "  演示页面：http://127.0.0.1:8000/"
Write-Host "  Neo4j 浏览器：http://127.0.0.1:7474"
Write-Host "  one-api：http://127.0.0.1:3000"
Write-Host ""
Write-Host "请保持此窗口开启；关闭窗口可能停止演示服务。"
