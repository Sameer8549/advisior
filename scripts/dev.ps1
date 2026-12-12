<#
.SYNOPSIS
    Starts both the FastAPI backend and Vite frontend dev server together on Windows.
#>
[CmdletBinding()]
param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 8443
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$PnpmCmd = (Get-Command pnpm -ErrorAction Stop).Source

if (-not (Test-Path $VenvPython)) {
    throw "backend/.venv not found. Run scripts/setup_windows.ps1 first."
}

$env:VITE_API_URL = "http://127.0.0.1:$BackendPort"
$env:FRONTEND_ORIGIN = "http://127.0.0.1:$FrontendPort,http://localhost:$FrontendPort"
Write-Host "Starting Crop Advisor backend on http://127.0.0.1:$BackendPort ..."
$backendProc = Start-Process -FilePath $VenvPython `
    -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "$BackendPort") `
    -WorkingDirectory $BackendDir `
    -PassThru `
    -NoNewWindow

try {
    Write-Host "Starting Crop Advisor frontend on http://127.0.0.1:$FrontendPort (VITE_API_URL=$env:VITE_API_URL)..."
    Push-Location $FrontendDir
    try {
        $env:PORT = "$FrontendPort"
        & $PnpmCmd dev
    } finally {
        Pop-Location
    }
} finally {
    if ($backendProc -and -not $backendProc.HasExited) {
        Write-Host "Stopping backend process ($($backendProc.Id))..."
        Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
    }
}
