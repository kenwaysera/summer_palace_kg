#requires -Version 5.1
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path $PSScriptRoot -Parent
$WorkspaceRoot = Split-Path $ProjectRoot -Parent
$Neo4jDir = Join-Path $WorkspaceRoot "tools\neo4j"
$LogDir = Join-Path $Neo4jDir "logs"

if (Test-NetConnection 127.0.0.1 -Port 7687 -InformationLevel Quiet -WarningAction SilentlyContinue) {
    Write-Host "Neo4j 已在运行：bolt://127.0.0.1:7687 / http://127.0.0.1:7474"
    exit 0
}

$javaHome = $env:JAVA_HOME
if (-not $javaHome -or -not (Test-Path (Join-Path $javaHome "bin\java.exe"))) {
    foreach ($candidate in @(
        "C:\Program Files\Java\jdk-26.0.2.1",
        "C:\Program Files\Java\jdk-26",
        "C:\Program Files\Java\jdk-21",
        "C:\Program Files\Java\jdk-17"
    )) {
        if (Test-Path (Join-Path $candidate "bin\java.exe")) {
            $javaHome = $candidate
            break
        }
    }
}

if ($javaHome) {
    $javaExe = Join-Path $javaHome "bin\java.exe"
    $env:JAVA_HOME = $javaHome
} else {
    $javaCommand = Get-Command java -ErrorAction SilentlyContinue
    if (-not $javaCommand) {
        Write-Error "找不到 Java，请安装 JDK 并设置 JAVA_HOME。"
        exit 1
    }
    $javaExe = $javaCommand.Source
}

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$stdout = Join-Path $LogDir "console.out.log"
$stderr = Join-Path $LogDir "console.err.log"
$classpath = "$Neo4jDir\lib\*"

Write-Host "正在启动 Neo4j（$javaExe）..."
$process = Start-Process -FilePath $javaExe `
    -ArgumentList @("-cp", $classpath, "-Dbasedir=$Neo4jDir", "org.neo4j.server.startup.Neo4jCommand", "console") `
    -WorkingDirectory $Neo4jDir `
    -WindowStyle Hidden `
    -RedirectStandardOutput $stdout `
    -RedirectStandardError $stderr `
    -PassThru

$deadline = (Get-Date).AddSeconds(180)
while ((Get-Date) -lt $deadline) {
    if (Test-NetConnection 127.0.0.1 -Port 7687 -InformationLevel Quiet -WarningAction SilentlyContinue) {
        Write-Host "Neo4j 已就绪（PID $($process.Id)）：bolt://127.0.0.1:7687，浏览器 http://127.0.0.1:7474"
        exit 0
    }
    Start-Sleep -Seconds 3
}

Write-Error "Neo4j 未在 180 秒内启动。请查看 $stderr"
exit 1
