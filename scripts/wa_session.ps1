<#
.SYNOPSIS
  Start a local WhatsApp demo session (webhook/card tunnel + backend) without ever writing secrets to backend/.env.
.DESCRIPTION
  - Verifies cloudflared is installed (prints winget install command if missing).
  - Loads backend/.env.whatsapp.local into this PowerShell process environment ONLY.
  - Starts scripts/wa_tunnel.mjs, reads the generated trycloudflare.com URL, prints the exact Twilio Sandbox URL to paste.
  - Sets WHATSAPP_PUBLIC_BASE_URL and WHATSAPP_TWILIO_WEBHOOK_URL automatically for this session and warns loudly if pre-existing values disagree.
  - Starts uvicorn on 127.0.0.1:8000 and unsets all loaded variables + stops both processes on Ctrl+C.
#>
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RepoRoot "backend"
$LocalEnvFile = Join-Path $BackendDir ".env.whatsapp.local"
$PythonExe = Join-Path $BackendDir ".venv\Scripts\python.exe"
$TunnelScript = Join-Path $RepoRoot "scripts\wa_tunnel.mjs"

if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) {
    Write-Host "cloudflared is not installed." -ForegroundColor Yellow
    Write-Host "Install it with: winget install --id Cloudflare.cloudflared"
    exit 1
}

if (-not (Test-Path $LocalEnvFile)) {
    Write-Host "Missing $LocalEnvFile" -ForegroundColor Red
    Write-Host "Copy backend\.env.whatsapp.local.example to backend\.env.whatsapp.local and fill values locally."
    exit 1
}

$LoadedVars = New-Object System.Collections.Generic.List[string]
$TunnelProc = $null
$BackendProc = $null
$TunnelOut = [System.IO.Path]::GetTempFileName()
$TunnelErr = [System.IO.Path]::GetTempFileName()

try {
    # Load ONLY into current process env (never writes to backend/.env, never prints values).
    Get-Content $LocalEnvFile | ForEach-Object {
        $line = $_.Trim()
        if (-not $line -or $line.StartsWith("#") -or ($line -notmatch "=")) { return }
        $idx = $line.IndexOf("=")
        $key = $line.Substring(0, $idx).Trim()
        $val = $line.Substring($idx + 1).Trim().Trim('"').Trim("'")
        if ($key) {
            Set-Item -Path "Env:$key" -Value $val
            [void]$LoadedVars.Add($key)
        }
    }

    $priorBase = if ($env:WHATSAPP_PUBLIC_BASE_URL) { $env:WHATSAPP_PUBLIC_BASE_URL.Trim().TrimEnd("/") } else { "" }
    $priorHook = if ($env:WHATSAPP_TWILIO_WEBHOOK_URL) { $env:WHATSAPP_TWILIO_WEBHOOK_URL.Trim() } else { "" }

    Write-Host "[wa-session] Starting webhook + signed-card tunnel..."
    $TunnelProc = Start-Process -FilePath "node" -ArgumentList @($TunnelScript) -WorkingDirectory $RepoRoot `
        -RedirectStandardOutput $TunnelOut -RedirectStandardError $TunnelErr -NoNewWindow -PassThru

    $TunnelOrigin = $null
    for ($i = 0; $i -lt 40; $i++) {
        Start-Sleep -Milliseconds 500
        if ($TunnelProc.HasExited) {
            throw "wa_tunnel.mjs exited early (code=$($TunnelProc.ExitCode))."
        }
        $combined = ""
        if (Test-Path $TunnelOut) { $combined += (Get-Content $TunnelOut -Raw -ErrorAction SilentlyContinue) }
        if (Test-Path $TunnelErr) { $combined += (Get-Content $TunnelErr -Raw -ErrorAction SilentlyContinue) }
        if ($combined -match "(https://[a-z0-9-]+\.trycloudflare\.com)") {
            $TunnelOrigin = $matches[1]
            break
        }
    }

    if (-not $TunnelOrigin) {
        throw "Timed out waiting for trycloudflare.com URL from cloudflared."
    }

    $WebhookUrl = "$TunnelOrigin/v1/whatsapp/webhook"
    if ($priorBase -and $priorBase -ne $TunnelOrigin) {
        Write-Warning "WHATSAPP_PUBLIC_BASE_URL ($priorBase) disagreed with live tunnel ($TunnelOrigin). Overriding for this session."
    }
    if ($priorHook -and $priorHook -ne $WebhookUrl) {
        Write-Warning "WHATSAPP_TWILIO_WEBHOOK_URL ($priorHook) disagreed with live tunnel ($WebhookUrl). Overriding for this session."
    }

    $env:WHATSAPP_PUBLIC_BASE_URL = $TunnelOrigin
    $env:WHATSAPP_TWILIO_WEBHOOK_URL = $WebhookUrl
    $env:WHATSAPP_PUBLIC_MEDIA_BASE_URL = $TunnelOrigin
    foreach ($k in @("WHATSAPP_PUBLIC_BASE_URL", "WHATSAPP_TWILIO_WEBHOOK_URL", "WHATSAPP_PUBLIC_MEDIA_BASE_URL")) {
        if (-not $LoadedVars.Contains($k)) { [void]$LoadedVars.Add($k) }
    }

    Write-Host ""
    Write-Host "============================================================"
    Write-Host "WHATSAPP DEMO SESSION LIVE (Twilio Sandbox = DEMO ONLY)"
    Write-Host "Tunnel Origin : $TunnelOrigin"
    Write-Host "Twilio Paste  : $WebhookUrl"
    Write-Host "  1. Open Twilio Console -> Messaging -> Try it out -> Send a WhatsApp message -> Sandbox settings"
    Write-Host "  2. Paste 'When a message comes in' (HTTP POST): $WebhookUrl"
    Write-Host "  3. Click Save"
    Write-Host "REMINDER: Press Ctrl+C to stop both processes & clear env vars."
    Write-Host "============================================================"
    Write-Host ""

    Write-Host "[wa-session] Starting backend on http://127.0.0.1:8000 ..."
    $BackendProc = Start-Process -FilePath $PythonExe `
        -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000") `
        -WorkingDirectory $BackendDir -NoNewWindow -PassThru

    Wait-Process -Id $BackendProc.Id
}
finally {
    Write-Host "`n[wa-session] Cleaning up processes and clearing session env vars..."
    if ($BackendProc -and -not $BackendProc.HasExited) { Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue }
    if ($TunnelProc -and -not $TunnelProc.HasExited) { Stop-Process -Id $TunnelProc.Id -Force -ErrorAction SilentlyContinue }
    foreach ($varName in $LoadedVars) {
        Remove-Item -Path "Env:$varName" -ErrorAction SilentlyContinue
    }
    Remove-Item -Path $TunnelOut, $TunnelErr -Force -ErrorAction SilentlyContinue
    Write-Host "[wa-session] Stopped cleanly. Session env vars cleared."
}
