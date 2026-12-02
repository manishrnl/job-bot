# One-time setup on Windows. Run from this folder:
#   powershell -ExecutionPolicy Bypass -File setup.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (Get-Command py -ErrorAction SilentlyContinue) { py -3 -m venv .venv }
else { python -m venv .venv }

.\.venv\Scripts\python.exe -m pip install -q --upgrade pip
.\.venv\Scripts\python.exe -m pip install -q -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -c "from jobbot.config import initialize_settings; initialize_settings()"
Write-Host "Done. Add API credentials to .env, edit settings\, then run:  .\jb init C:\path\to\Profile.pdf"
