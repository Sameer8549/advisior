<#
.SYNOPSIS
    Runs full verification via backend/.venv and scripts/collect_results.py.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if ($RepoRoot -match "(?i)OneDrive") {
    Write-Warning "Repository path '$RepoRoot' appears to be inside OneDrive. Move it outside OneDrive (e.g. C:\dev\advisior)."
}

$VenvPython = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Error "backend/.venv not found. Run scripts/setup_windows.ps1 first."
    exit 1
}

$Collector = Join-Path $RepoRoot "scripts\collect_results.py"
& $VenvPython $Collector
exit $LASTEXITCODE
