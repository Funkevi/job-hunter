# Starts Job Hunter at http://localhost:8000 (first run creates a virtualenv and installs dependencies)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating virtual environment..."
    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -q -r backend\requirements.txt
}
if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }

Write-Host "Job Hunter running at http://localhost:8000  (Ctrl+C to stop)"
Start-Process "http://localhost:8000"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --port 8000
