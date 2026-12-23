param(
    [switch]$Launch,
    [switch]$InstallMachineToolsOnly
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Update-ProcessPath {
    $current = @($env:Path -split ";" | Where-Object { $_ })
    $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $user = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = (@($machine, $user) + $current |
        Where-Object { $_ } |
        Select-Object -Unique) -join ";"
}

function Get-CommandOutput([string]$Name, [string[]]$Arguments) {
    $command = Get-Command $Name -ErrorAction SilentlyContinue
    if (-not $command) { return "" }
    $previousErrorActionPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        return (& $command.Source @Arguments 2>&1 | Out-String).Trim()
    } finally {
        $ErrorActionPreference = $previousErrorActionPreference
    }
}

function Invoke-NativeCommand(
    [string]$FilePath,
    [string[]]$Arguments,
    [string]$FailureMessage
) {
    $previousErrorActionPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        & $FilePath @Arguments
        $exitCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previousErrorActionPreference
    }
    if ($exitCode -ne 0) {
        throw "$FailureMessage (exit code $exitCode)."
    }
}

function Get-PythonRuntime {
    $candidates = @(
        @{ Name = "py.exe"; PrefixArguments = @("-3.12") },
        @{ Name = "python.exe"; PrefixArguments = @() }
    )
    foreach ($candidate in $candidates) {
        $command = Get-Command $candidate.Name -ErrorAction SilentlyContinue
        if (-not $command) { continue }
        $previousErrorActionPreference = $ErrorActionPreference
        try {
            $ErrorActionPreference = "Continue"
            $output = (& $command.Source @($candidate.PrefixArguments) --version 2>&1 | Out-String).Trim()
        } finally {
            $ErrorActionPreference = $previousErrorActionPreference
        }
        if ($LASTEXITCODE -ne 0) { continue }

        $match = [regex]::Match($output, 'Python\s+(\d+)\.(\d+)')
        if (-not $match.Success) { continue }
        $major = [int]$match.Groups[1].Value
        $minor = [int]$match.Groups[2].Value
        if (($major -gt 3) -or ($major -eq 3 -and $minor -ge 12)) {
            return [pscustomobject]@{
                Source = $command.Source
                PrefixArguments = [string[]]$candidate.PrefixArguments
                Version = "$major.$minor"
            }
        }
    }
    return $null
}

function Test-Toolchain {
    Update-ProcessPath

    $java = Get-CommandOutput "java.exe" @("-version")
    $javac = Get-CommandOutput "javac.exe" @("-version")
    $maven = Get-CommandOutput "mvn.cmd" @("-version")
    $node = Get-CommandOutput "node.exe" @("--version")
    $pythonRuntime = Get-PythonRuntime
    $powershell7 = Get-Command "pwsh.exe" -ErrorAction SilentlyContinue
    $intellij = Get-ChildItem -Path @(
        (Join-Path $env:ProgramFiles "JetBrains"),
        (Join-Path $env:LOCALAPPDATA "Programs\JetBrains"),
        (Join-Path $env:LOCALAPPDATA "Programs")
    ) -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -like "IntelliJ IDEA*" } |
        Select-Object -First 1

    $javaVersion = [regex]::Match($java, 'version\s+"?(\d+)').Groups[1].Value
    $javacVersion = [regex]::Match($javac, 'javac\s+(\d+)').Groups[1].Value
    $mavenVersion = [regex]::Match($maven, 'Apache Maven\s+(\d+\.\d+(?:\.\d+)?)').Groups[1].Value
    $nodeVersion = [regex]::Match($node, 'v?(\d+\.\d+\.\d+)').Groups[1].Value

    $nodeSupported = $false
    if ($nodeVersion) {
        $parsedNodeVersion = [version]$nodeVersion
        $nodeSupported = ($parsedNodeVersion.Major -gt 22) -or
            ($parsedNodeVersion.Major -eq 22 -and $parsedNodeVersion -ge [version]"22.12") -or
            ($parsedNodeVersion.Major -eq 20 -and $parsedNodeVersion -ge [version]"20.19")
    }

    return [pscustomobject]@{
        Java = ($javaVersion -and [int]$javaVersion -ge 21 -and
            $javacVersion -and [int]$javacVersion -ge 21)
        Maven = ($mavenVersion -and [version]$mavenVersion -ge [version]"3.9")
        Node = ($nodeSupported -and (Get-Command "npm.cmd" -ErrorAction SilentlyContinue))
        Python = [bool]$pythonRuntime
        PythonRuntime = $pythonRuntime
        PowerShell7 = [bool]$powershell7
        IntelliJ = [bool]$intellij
        JavaVersion = $javaVersion
        MavenVersion = $mavenVersion
        NodeVersion = $nodeVersion
    }
}

function Add-MachinePathEntry([string]$Entry) {
    if (-not $Entry -or -not (Test-Path -LiteralPath $Entry)) { return }
    $path = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $entries = @($path -split ";" | Where-Object { $_ })
    if (-not ($entries | Where-Object { $_.TrimEnd("\") -ieq $Entry.TrimEnd("\") })) {
        [Environment]::SetEnvironmentVariable("Path", (($Entry + $entries) -join ";"), "Machine")
    }
}

function Install-WingetPackage([string]$Id) {
    Write-Host "Installing $Id for all users..."
    $arguments = @(
        "install", "--id", $Id, "--exact", "--source", "winget", "--scope", "machine",
        "--accept-package-agreements", "--accept-source-agreements", "--silent",
        "--disable-interactivity"
    )
    Invoke-NativeCommand -FilePath "winget.exe" -Arguments $arguments `
        -FailureMessage "winget failed to install $Id"
}

function Install-Maven {
    $version = "3.10.3"
    $archiveName = "apache-maven-$version-bin.zip"
    $archivePath = Join-Path $env:TEMP $archiveName
    $downloadUrl = "https://dlcdn.apache.org/maven/maven-3/$version/binaries/$archiveName"
    $checksumUrl = "https://downloads.apache.org/maven/maven-3/$version/binaries/$archiveName.sha512"
    $installRoot = Join-Path $env:ProgramFiles "Apache\Maven"
    $installPath = Join-Path $installRoot "apache-maven-$version"

    Write-Host "Downloading and verifying Apache Maven $version..."
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $downloadUrl -OutFile $archivePath
        $checksumResponse = Invoke-WebRequest -UseBasicParsing -Uri $checksumUrl
        $expectedHash = [regex]::Match($checksumResponse.Content, '\b([A-Fa-f0-9]{128})\b').Groups[1].Value
        if (-not $expectedHash) { throw "Apache Maven checksum was missing or malformed." }
        $actualHash = (Get-FileHash -LiteralPath $archivePath -Algorithm SHA512).Hash
        if ($actualHash -ine $expectedHash) { throw "Apache Maven archive failed SHA-512 verification." }

        New-Item -ItemType Directory -Force -Path $installRoot | Out-Null
        Expand-Archive -LiteralPath $archivePath -DestinationPath $installRoot -Force
    } finally {
        if (Test-Path -LiteralPath $archivePath) {
            Remove-Item -LiteralPath $archivePath -Force
        }
    }

    if (-not (Test-Path -LiteralPath (Join-Path $installPath "bin\mvn.cmd"))) {
        throw "Apache Maven extraction did not create the expected installation."
    }
    [Environment]::SetEnvironmentVariable("MAVEN_HOME", $installPath, "Machine")
    [Environment]::SetEnvironmentVariable("MAVEN_HOME", $installPath, "Process")
    Add-MachinePathEntry (Join-Path $installPath "bin")
    $env:Path = "$(Join-Path $installPath 'bin');$env:Path"
}

function Install-MachineTools {
    if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        throw "Windows Package Manager (winget) is required. Install 'App Installer' from the Microsoft Store, then run this launcher again."
    }

    $tools = Test-Toolchain
    if (-not $tools.Java) { Install-WingetPackage "EclipseAdoptium.Temurin.21.JDK" }
    if (-not $tools.Maven) { Install-Maven }
    if (-not $tools.Node) { Install-WingetPackage "OpenJS.NodeJS.LTS" }
    if (-not $tools.Python) { Install-WingetPackage "Python.Python.3.12" }
    if (-not $tools.PowerShell7) { Install-WingetPackage "Microsoft.PowerShell" }
    if (-not $tools.IntelliJ) { Install-WingetPackage "JetBrains.IntelliJIDEA.Community" }

    Update-ProcessPath
    $javac = Get-Command "javac.exe" -ErrorAction Stop
    $javaHome = Split-Path (Split-Path $javac.Source -Parent) -Parent
    [Environment]::SetEnvironmentVariable("JAVA_HOME", $javaHome, "Machine")
    [Environment]::SetEnvironmentVariable("JAVA_HOME", $javaHome, "Process")
    Add-MachinePathEntry (Join-Path $javaHome "bin")

    Update-ProcessPath
    $mvn = Get-Command "mvn.cmd" -ErrorAction Stop
    $mavenHome = Split-Path (Split-Path $mvn.Source -Parent) -Parent
    [Environment]::SetEnvironmentVariable("MAVEN_HOME", $mavenHome, "Machine")
    [Environment]::SetEnvironmentVariable("MAVEN_HOME", $mavenHome, "Process")
    Add-MachinePathEntry (Join-Path $mavenHome "bin")
    Update-ProcessPath

    $installed = Test-Toolchain
    if (-not $installed.Java) { throw "Java 21 JDK could not be verified after installation." }
    if (-not $installed.Maven) { throw "Maven 3.9 or later could not be verified after installation." }
    if (-not $installed.Node) { throw "Node.js 20.19+ and npm could not be verified after installation." }
    if (-not $installed.Python) { throw "Python 3.12 or later could not be verified after installation." }
    if (-not $installed.PowerShell7) { throw "PowerShell 7 could not be verified after installation." }
    if (-not $installed.IntelliJ) { throw "IntelliJ IDEA Community could not be verified after installation." }
}

function New-ConsoleScript([string]$Title, [string]$Command, [string]$Directory) {
    $escapedDirectory = $Directory.Replace("'", "''")
    $script = "`$Host.UI.RawUI.WindowTitle = '$Title'; Set-Location -LiteralPath '$escapedDirectory'; $Command"
    return [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($script))
}

function Start-Console([string]$Title, [string]$Command, [string]$Directory) {
    $encoded = New-ConsoleScript $Title $Command $Directory
    Start-Process -FilePath "powershell.exe" -WorkingDirectory $Directory `
        -ArgumentList @("-NoExit", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", $encoded) | Out-Null
}

function Start-JobBotConsoles(
    [string]$Root,
    [string]$Frontend,
    [string]$SpringCommand,
    [string]$FrontendCommand
) {
    $terminal = Get-Command "wt.exe" -ErrorAction SilentlyContinue
    if (-not $terminal) {
        Write-Warning "Windows Terminal was not found; opening the services in separate PowerShell windows."
        Start-Console "JobBot Spring Boot" $SpringCommand $Root
        Start-Console "JobBot React" $FrontendCommand $Frontend
        return
    }

    $springScript = New-ConsoleScript "JobBot Spring Boot" $SpringCommand $Root
    $frontendScript = New-ConsoleScript "JobBot React" $FrontendCommand $Frontend
    $arguments = '-w 0 new-tab --title "JobBot Spring Boot" -d "' + $Root +
        '" powershell.exe -NoExit -NoProfile -ExecutionPolicy Bypass -EncodedCommand ' +
        $springScript + ' ; new-tab --title "JobBot React" -d "' + $Frontend +
        '" powershell.exe -NoExit -NoProfile -ExecutionPolicy Bypass -EncodedCommand ' +
        $frontendScript
    Start-Process -FilePath $terminal.Source -WorkingDirectory $Root -ArgumentList $arguments | Out-Null
}

function Wait-ForEndpoint([string]$Url, [int]$Seconds) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    do {
        try {
            $null = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 3
            return
        } catch {
            Start-Sleep -Seconds 1
        }
    } while ((Get-Date) -lt $deadline)
    throw "Service did not become ready at $Url. Check the service console for its startup error."
}

if ($InstallMachineToolsOnly) {
    Install-MachineTools
    exit 0
}

$tools = Test-Toolchain
$machineJavaHome = [Environment]::GetEnvironmentVariable("JAVA_HOME", "Machine")
$machineMavenHome = [Environment]::GetEnvironmentVariable("MAVEN_HOME", "Machine")
$needsMachineSetup = -not ($tools.Java -and $tools.Maven -and $tools.Node -and
    $tools.Python -and $tools.PowerShell7 -and $tools.IntelliJ -and
    $machineJavaHome -and $machineMavenHome)

if ($needsMachineSetup) {
    if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        throw "winget is not available. Install 'App Installer' from the Microsoft Store, then run this launcher again."
    }
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Write-Host "First-time setup needs administrator approval to install system-wide tools and update PATH."
        $arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -InstallMachineToolsOnly'
        $installer = Start-Process -FilePath "powershell.exe" -Verb RunAs `
            -ArgumentList $arguments -Wait -PassThru
        if ($installer.ExitCode -ne 0) {
            throw "System-wide tool installation failed (exit code $($installer.ExitCode))."
        }
    } else {
        Install-MachineTools
    }
}

Update-ProcessPath
$tools = Test-Toolchain
if (-not ($tools.Java -and $tools.Maven -and $tools.Node -and $tools.Python -and
    $tools.PowerShell7 -and $tools.IntelliJ)) {
    $tools | Format-List | Out-Host
    throw "A required system tool is missing or outdated. Resolve the versions above and rerun setup."
}

$javaHome = [Environment]::GetEnvironmentVariable("JAVA_HOME", "Machine")
$mavenHome = [Environment]::GetEnvironmentVariable("MAVEN_HOME", "Machine")
if (-not $javaHome -or -not $mavenHome) {
    throw "JAVA_HOME or MAVEN_HOME is not set at the system level. Rerun this script as an administrator."
}
$env:JAVA_HOME = $javaHome
$env:MAVEN_HOME = $mavenHome

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    $venvArguments = @($tools.PythonRuntime.PrefixArguments) + @("-m", "venv", ".venv")
    Invoke-NativeCommand -FilePath $tools.PythonRuntime.Source -Arguments $venvArguments `
        -FailureMessage "Could not create the Python virtual environment"
}
$pythonExe = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$requirements = Join-Path $PSScriptRoot "requirements.txt"
$requirementsHash = (Get-FileHash -LiteralPath $requirements -Algorithm SHA256).Hash
$pythonMarker = Join-Path $PSScriptRoot ".venv\jobbot-requirements.sha256"
if (-not (Test-Path -LiteralPath $pythonMarker) -or
    (Get-Content -LiteralPath $pythonMarker -Raw).Trim() -ne $requirementsHash) {
    Invoke-NativeCommand -FilePath $pythonExe -Arguments @("-m", "pip", "install", "--upgrade", "pip") `
        -FailureMessage "Could not upgrade pip"
    Invoke-NativeCommand -FilePath $pythonExe -Arguments @("-m", "pip", "install", "-r", $requirements) `
        -FailureMessage "Python dependency installation failed"
    Invoke-NativeCommand -FilePath $pythonExe -Arguments @("-m", "playwright", "install", "chromium") `
        -FailureMessage "Playwright Chromium installation failed"
    Set-Content -LiteralPath $pythonMarker -Value $requirementsHash -NoNewline
}

$envPath = Join-Path $PSScriptRoot ".env"
if (-not (Test-Path -LiteralPath $envPath)) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot ".env.example") -Destination $envPath
    Write-Host "Created .env from .env.example. Add any required API credentials there."
}
Invoke-NativeCommand -FilePath $pythonExe `
    -Arguments @("-c", "from jobbot.config import initialize_settings; initialize_settings()") `
    -FailureMessage "Could not initialize the private YAML settings under settings\."

$frontend = Join-Path $PSScriptRoot "frontend-react-web-pages"
$frontendLock = Join-Path $frontend "package-lock.json"
$frontendHash = (Get-FileHash -LiteralPath $frontendLock -Algorithm SHA256).Hash
$frontendMarker = Join-Path $frontend "node_modules\.jobbot-package-lock.sha256"
if (-not (Test-Path -LiteralPath (Join-Path $frontend "node_modules\vite\package.json")) -or
    -not (Test-Path -LiteralPath $frontendMarker) -or
    (Get-Content -LiteralPath $frontendMarker -Raw -ErrorAction SilentlyContinue).Trim() -ne $frontendHash) {
    Write-Host "Installing React dashboard dependencies..."
    Invoke-NativeCommand -FilePath "npm.cmd" -Arguments @("--prefix", $frontend, "ci") `
        -FailureMessage "Frontend dependency installation failed"
    Set-Content -LiteralPath $frontendMarker -Value $frontendHash -NoNewline
}

Write-Host "Setup complete. Java $($tools.JavaVersion), Maven $($tools.MavenVersion), Node.js $($tools.NodeVersion)."
Write-Host "Private YAML settings are ready under settings\. Add API credentials to .env before AI features."

if ($Launch) {
    $root = $PSScriptRoot
    $escapedRoot = $root.Replace("'", "''")
    $pomPath = (Join-Path $root "backend-spring\pom.xml").Replace("'", "''")
    $springCommand = "`$env:JOBBOT_ROOT = '$escapedRoot'; mvn.cmd -f '$pomPath' spring-boot:run"
    $frontendCommand = "npm.cmd run dev"

    Write-Host "Starting Spring Boot and React..."
    Start-JobBotConsoles $root $frontend $springCommand $frontendCommand

    Write-Host "Waiting for Spring Boot and React..."
    Wait-ForEndpoint "http://127.0.0.1:8080/api/health" 300
    Wait-ForEndpoint "http://127.0.0.1:5173/" 60
    Start-Process "http://127.0.0.1:5173/"
    Write-Host "JobBot is ready at http://127.0.0.1:5173/"
}
