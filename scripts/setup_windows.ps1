<#
.SYNOPSIS
    Idempotent Windows setup script for Advisior (Crop Advisor).
    Safe to re-run; never deletes node_modules, .venv, or lockfiles.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Write-Host "Repo root: $RepoRoot"

# 1. Warn if repo is inside OneDrive
if ($RepoRoot -match "(?i)OneDrive") {
    Write-Warning "Repository path '$RepoRoot' appears to be inside OneDrive. Move it outside OneDrive (e.g. C:\dev\advisior) to avoid file-locking and build issues."
}

# 2. Check Node, corepack, and pnpm
function Assert-Tool {
    param([string]$Name)
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    if (-not $cmd) {
        throw "Required tool '$Name' was not found on PATH. Install it and re-run setup_windows.ps1."
    }
    return $cmd.Source
}

$nodePath = Assert-Tool "node"
$corepackPath = Assert-Tool "corepack"
$pnpmPath = Assert-Tool "pnpm"
$pythonPath = Assert-Tool "python"

Write-Host ("node:     {0} ({1})" -f (& $nodePath -v), $nodePath)
Write-Host ("corepack: {0}" -f $corepackPath)
Write-Host ("pnpm:     {0} ({1})" -f (& $pnpmPath -v), $pnpmPath)
Write-Host ("python:   {0} ({1})" -f (& $pythonPath --version 2>&1), $pythonPath)

# 3. Create backend/.venv with Python 3.11 if missing (never delete existing .venv)
$VenvDir = Join-Path $RepoRoot "backend\.venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating backend/.venv (Python 3.11)..."
    $uvCmd = Get-Command uv -ErrorAction SilentlyContinue
    if ($uvCmd) {
        & $uvCmd.Source venv $VenvDir --python 3.11 --seed
        if ($LASTEXITCODE -ne 0) { throw "Failed to create Python 3.11 backend/.venv via uv" }
    } else {
        $py311 = Get-Command python3.11 -ErrorAction SilentlyContinue
        if ($py311) {
            & $py311.Source -m venv $VenvDir
        } else {
            & $pythonPath -m venv $VenvDir
        }
        if ($LASTEXITCODE -ne 0) { throw "Failed to create backend/.venv" }
    }
} else {
    Write-Host "Using existing backend/.venv (preserved)."
}

# 4. Install pinned backend requirements (dev includes prod pins)
$ReqFile = Join-Path $RepoRoot "backend\requirements-dev.txt"
if (-not (Test-Path $ReqFile)) {
    $ReqFile = Join-Path $RepoRoot "backend\requirements.txt"
}
if (Test-Path $ReqFile) {
    Write-Host "Installing backend requirements ($ReqFile) into backend/.venv..."
    & $VenvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "Failed to upgrade pip in backend/.venv" }
    & $VenvPython -m pip install -r $ReqFile
    if ($LASTEXITCODE -ne 0) { throw "Failed to install $ReqFile" }
} else {
    Write-Warning "backend/requirements-dev.txt not found; skipping Python package install."
}

# 5. Install frontend dependencies with frozen lockfile (never delete node_modules or lockfile)
$FrontendDir = Join-Path $RepoRoot "frontend"
$PkgJson = Join-Path $FrontendDir "package.json"
if (Test-Path $PkgJson) {
    Write-Host "Installing frontend packages via pnpm install --frozen-lockfile..."
    Push-Location $FrontendDir
    try {
        & $pnpmPath install --frozen-lockfile
        if ($LASTEXITCODE -ne 0) { throw "pnpm install --frozen-lockfile failed" }
    } finally {
        Pop-Location
    }
} else {
    Write-Warning "frontend/package.json not found; skipping pnpm install."
}

# 6. Install Playwright browsers if Playwright CLI is available
$VenvPlaywright = Join-Path $VenvDir "Scripts\playwright.exe"
$FrontendPlaywrightCmd = Join-Path $FrontendDir "node_modules\.bin\playwright.cmd"
if (Test-Path $VenvPlaywright) {
    Write-Host "Installing Playwright browsers via backend/.venv..."
    & $VenvPlaywright install chromium
    if ($LASTEXITCODE -ne 0) { throw "Playwright browser install (venv) failed" }
} elseif (Test-Path $FrontendPlaywrightCmd) {
    Write-Host "Installing Playwright browsers via frontend..."
    Push-Location $FrontendDir
    try {
        & $pnpmPath exec playwright install chromium
        if ($LASTEXITCODE -ne 0) { throw "Playwright browser install (frontend) failed" }
    } finally {
        Pop-Location
    }
} else {
    Write-Host "Playwright CLI not installed yet; browser install will run once Playwright is added."
}

# 7. Check required environment variable NAMES (never print values!)
$EnvFile = Join-Path $RepoRoot "backend\.env"
$EnvMap = @{}
if (Test-Path $EnvFile) {
    Write-Host "Checking key status from backend/.env and environment (values hidden):"
    foreach ($line in Get-Content $EnvFile) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith("#")) { continue }
        $idx = $trimmed.IndexOf("=")
        if ($idx -gt 0) {
            $k = $trimmed.Substring(0, $idx).Trim()
            $v = $trimmed.Substring($idx + 1).Trim()
            $EnvMap[$k] = $v
        }
    }
} else {
    Write-Warning "backend/.env not found. Copy backend/.env.example to backend/.env and add your API keys."
}

$KeyNames = @(
    "SARVAM_API_KEY",
    "GNANI_API_KEY",
    "GROQ_API_KEY",
    "DATA_GOV_IN_API_KEY",
    "VAPID_PUBLIC_KEY",
    "VAPID_PRIVATE_KEY"
)
foreach ($name in $KeyNames) {
    $fileVal = if ($EnvMap.ContainsKey($name)) { $EnvMap[$name] } else { "" }
    $procVal = [Environment]::GetEnvironmentVariable($name)
    if ($fileVal -or $procVal) {
        Write-Host ("  {0}: SET" -f $name)
    } else {
        Write-Host ("  {0}: MISSING" -f $name)
    }
}

Write-Host "Setup check complete."
