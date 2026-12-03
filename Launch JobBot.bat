@echo off
setlocal

set "ROOT=%~dp0"
set "ROOT_DIR=%ROOT:~0,-1%"
set "FRONTEND=%ROOT%frontend-react-web-pages"

where java >nul 2>nul || goto :missing_java
where mvn >nul 2>nul || goto :missing_maven
where node >nul 2>nul || goto :missing_node
where npm >nul 2>nul || goto :missing_npm
where wt >nul 2>nul || goto :missing_windows_terminal

if not exist "%ROOT%.venv\Scripts\python.exe" goto :missing_python_env
if not exist "%FRONTEND%\node_modules\.bin\vite.cmd" goto :missing_frontend_deps
if not exist "%ROOT%config.example.yaml" goto :missing_settings_template

if not exist "%ROOT%.env" (
  if not exist "%ROOT%.env.example" goto :missing_env_template
  copy /Y "%ROOT%.env.example" "%ROOT%.env" >nul
  if errorlevel 1 goto :env_creation_failed
  echo Created .env from .env.example. Add any required credentials to it.
)

echo Checking for missing private settings files...
"%ROOT%.venv\Scripts\python.exe" -c "from jobbot.config import CONFIG_PARTS, SETTINGS, initialize_settings; initialize_settings() if any(not (SETTINGS / name).is_file() for name in CONFIG_PARTS) else None"
if errorlevel 1 goto :settings_creation_failed

echo Opening one Windows Terminal window with JobBot service tabs...
wt.exe -w 0 new-tab --title "Spring Boot" --suppressApplicationTitle --startingDirectory "%ROOT_DIR%" cmd.exe /k mvn -o -f backend-spring\pom.xml -Dspring-boot.run.arguments=--jobbot.root=.. spring-boot:run ; new-tab --title "React" --suppressApplicationTitle --startingDirectory "%FRONTEND%" cmd.exe /k npm run dev
if errorlevel 1 (
  echo Could not start Windows Terminal tabs.
  goto :failed
)

echo Waiting for Spring Boot and React to become ready...
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference = 'Stop'; $limits = @(@{ Url = 'http://127.0.0.1:8080/api/health'; Seconds = 120 }, @{ Url = 'http://127.0.0.1:5173/'; Seconds = 60 }); foreach ($item in $limits) { $deadline = (Get-Date).AddSeconds($item.Seconds); $ready = $false; do { try { $null = Invoke-WebRequest -UseBasicParsing -Uri $item.Url -TimeoutSec 3; $ready = $true; break } catch { Start-Sleep -Seconds 1 } } while ((Get-Date) -lt $deadline); if (-not $ready) { Write-Error ('Service did not become ready: ' + $item.Url); exit 1 } }"
if errorlevel 1 (
  echo Startup failed. Check the Spring Boot and React windows for errors.
  goto :failed
)

start "" "http://127.0.0.1:5173/"
echo JobBot is ready at http://127.0.0.1:5173/
exit /b 0

:missing_java
echo Java was not found on PATH. Configure Java 21 or later, then retry.
goto :failed

:missing_maven
echo Maven was not found on PATH. Configure Maven 3.9 or later, then retry.
goto :failed

:missing_node
echo Node.js was not found on PATH. Configure Node.js, then retry.
goto :failed

:missing_npm
echo npm was not found on PATH. Configure npm, then retry.
goto :failed

:missing_windows_terminal
echo Windows Terminal (wt.exe) was not found on PATH.
echo Install or enable Windows Terminal to start both services in named tabs.
goto :failed

:missing_python_env
echo The existing Python environment was not found at .venv\Scripts\python.exe.
echo Configure the project environment before starting JobBot.
goto :failed

:missing_frontend_deps
echo React dependencies were not found in frontend-react-web-pages\node_modules.
echo Configure the frontend dependencies before starting JobBot.
goto :failed

:missing_settings_template
echo The settings template config.example.yaml was not found.
goto :failed

:missing_env_template
echo The environment template .env.example was not found.
goto :failed

:env_creation_failed
echo Could not create .env from .env.example.
goto :failed

:settings_creation_failed
echo Could not initialize the private settings files.
goto :failed

:failed
echo.
pause
exit /b 1