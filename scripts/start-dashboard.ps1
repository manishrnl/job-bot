param([switch]$NoBrowser)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $root

function Import-DatabaseEnvironment([string]$path) {
    if (-not (Test-Path -LiteralPath $path)) { return }
    foreach ($line in Get-Content -LiteralPath $path) {
        if ($line -match '^\s*(?:export\s+)?(DATABASE[-_]URL|DATABASE[-_]USERNAME|DATABASE[-_]PASSWORD)\s*=\s*(.*?)\s*$') {
            $name = $matches[1].ToUpperInvariant().Replace("-", "_")
            $value = $matches[2].Trim()
            if ($value.Length -ge 2) {
                $first = $value.Substring(0, 1)
                $last = $value.Substring($value.Length - 1, 1)
                if (($first -eq '"' -and $last -eq '"') -or ($first -eq "'" -and $last -eq "'")) {
                    $value = $value.Substring(1, $value.Length - 2)
                }
            }
            if ($name -eq "DATABASE_URL") {
                $value = $value -replace "channel_binding=", "channelBinding="
            }
            [Environment]::SetEnvironmentVariable($name, $value, [EnvironmentVariableTarget]::Process)
        }
    }
}

Import-DatabaseEnvironment (Join-Path $root ".env")

function Require-Command([string]$name) {
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
        throw "$name is required. Install the project prerequisites described in README.md, then retry."
    }
}

function Get-JobBotHealth {
    try {
        $result = Invoke-RestMethod -Uri "$baseUrl/api/health" -TimeoutSec 2
        if ($result.ok -and $null -ne $result.total -and $result.version) {
            return $result
        }
        $script:lastHealthError = "The endpoint did not return a JobBot health response."
    } catch {
        $script:lastHealthError = $_.Exception.Message
    }
    return $null
}

Require-Command "node"
Require-Command "npm"
Require-Command "mvn"
Require-Command "java"

$baseUrl = "http://127.0.0.1:8080"
function Open-JobBotBrowser {
    if ($NoBrowser) { return }
    $edgeCandidates = @(
        (Join-Path ${env:ProgramFiles(x86)} "Microsoft\Edge\Application\msedge.exe"),
        (Join-Path $env:ProgramFiles "Microsoft\Edge\Application\msedge.exe"),
        (Join-Path $env:LOCALAPPDATA "Microsoft\Edge\Application\msedge.exe")
    )
    $edge = $edgeCandidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
    if ($edge) {
        Start-Process -FilePath $edge -ArgumentList $baseUrl
    } else {
        Start-Process $baseUrl
    }
}

if ($null -ne (Get-JobBotHealth)) {
    Open-JobBotBrowser
    exit 0
}

$portInUse = Test-NetConnection -ComputerName "127.0.0.1" -Port 8080 -InformationLevel Quiet -WarningAction SilentlyContinue
if ($portInUse) {
    throw "Port 8080 is already in use by another process. Close that local service and retry."
}

$frontend = Join-Path $root "frontend-react-web-pages"
if (-not (Test-Path (Join-Path $frontend "node_modules"))) {
    Write-Host "Installing React dashboard dependencies..."
    npm --prefix $frontend install
    if ($LASTEXITCODE -ne 0) { throw "Frontend dependency installation failed." }
}

Write-Host "Building the JobBot browser interface..."
npm --prefix $frontend run build
if ($LASTEXITCODE -ne 0) { throw "Frontend build failed." }

Write-Host "Building the local Spring Boot service..."
mvn -f (Join-Path $root "backend-spring\pom.xml") -DskipTests package
if ($LASTEXITCODE -ne 0) { throw "Spring Boot build failed." }

$logs = Join-Path $root "output\dashboard"
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$jar = Join-Path $root "backend-spring\target\jobbot-dashboard-backend.jar"
$process = Start-Process -FilePath (Get-Command java).Source `
    -ArgumentList @("-jar", "`"$jar`"") `
    -WorkingDirectory $root `
    -WindowStyle Hidden `
    -PassThru `
    -RedirectStandardOutput (Join-Path $logs "spring-boot.log") `
    -RedirectStandardError (Join-Path $logs "spring-boot-error.log")

Set-Content -Path (Join-Path $logs "backend.pid") -Value $process.Id
$ready = $false
for ($attempt = 0; $attempt -lt 100; $attempt++) {
    if ($process.HasExited) {
        throw "The local service stopped during startup. Check output\dashboard\spring-boot.log."
    }
    if ($null -ne (Get-JobBotHealth)) {
        $ready = $true
        break
    }
    Start-Sleep -Milliseconds 500
}

if (-not $ready) {
    if (-not $process.HasExited) { Stop-Process -Id $process.Id }
    throw "JobBot did not become ready. Check output\dashboard logs. Last health check: $script:lastHealthError"
}

Open-JobBotBrowser

Write-Host "JobBot is ready at $baseUrl"
