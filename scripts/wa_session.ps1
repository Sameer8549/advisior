<#
.SYNOPSIS
  Single entry point for a local Twilio WhatsApp demo session (tunnel + backend).
.DESCRIPTION
  1. Verifies cloudflared is installed (prints winget install command if missing).
  2. Loads backend/.env.whatsapp.local into THIS PowerShell process only (never prints secrets, never edits backend/.env).
  3. Starts scripts/wa_tunnel.mjs and waits for the live trycloudflare.com URL.
  4. Sets WHATSAPP_PUBLIC_BASE_URL, WHATSAPP_TWILIO_WEBHOOK_URL, and WHATSAPP_PUBLIC_MEDIA_BASE_URL for this session
     (warning loudly if pre-existing env values disagreed).
  5. Starts the backend on 127.0.0.1:8000 with that environment and performs a startup self-check verifying /health
     and printing "Signature validation expects: <url>" from the backend's own startup log line.
  6. Watches the tunnel output and warns loudly if the tunnel URL changes while running.
  7. Cleans up both processes and unsets all loaded session env vars on Ctrl+C.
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
    Write-Host "Copy backend\.env.whatsapp.local.example to backend\.env.whatsapp.local and fill the four demo values locally."
    exit 1
}

# Check port 8000 isn't already bound by a separate backend process.
$portInUse = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if ($portInUse) {
    Write-Host "Port 8000 is already in use (PID $($portInUse[0].OwningProcess)). Stop the other backend first so only one backend runs." -ForegroundColor Red
    exit 1
}

$LoadedVars = New-Object System.Collections.Generic.List[string]
$TunnelProc = $null
$BackendProc = $null
$TunnelOut = [System.IO.Path]::GetTempFileName()
$TunnelErr = [System.IO.Path]::GetTempFileName()
$BackendOut = [System.IO.Path]::GetTempFileName()
$BackendErr = [System.IO.Path]::GetTempFileName()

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

    # Verify required presence only (never echo secret values).
    if (-not $env:WHATSAPP_MEDIA_SIGNING_SECRET -or $env:WHATSAPP_MEDIA_SIGNING_SECRET.Trim().Length -lt 32) {
        Write-Host "ERROR: WHATSAPP_MEDIA_SIGNING_SECRET is missing or shorter than 32 chars in backend\.env.whatsapp.local." -ForegroundColor Red
        Write-Host "Generate one locally (do not paste in chat): python -c `"import secrets; print(secrets.token_hex(32))`""
        exit 1
    }
    if (-not $env:WHATSAPP_PUBLIC_NUMBER -or -not $env:WHATSAPP_SANDBOX_JOIN_PHRASE) {
        Write-Warning "WHATSAPP_PUBLIC_NUMBER or WHATSAPP_SANDBOX_JOIN_PHRASE is blank — the web app WhatsApp card will stay hidden until both are set."
    }

    $priorBase = if ($env:WHATSAPP_PUBLIC_BASE_URL) { $env:WHATSAPP_PUBLIC_BASE_URL.Trim().TrimEnd("/") } else { "" }
    $priorHook = if ($env:WHATSAPP_TWILIO_WEBHOOK_URL) { $env:WHATSAPP_TWILIO_WEBHOOK_URL.Trim() } else { "" }

    Write-Host "[wa-session] Starting webhook + signed-card tunnel..."
    $TunnelProc = Start-Process -FilePath "node" -ArgumentList @($TunnelScript) -WorkingDirectory $RepoRoot `
        -RedirectStandardOutput $TunnelOut -RedirectStandardError $TunnelErr -NoNewWindow -PassThru

    $TunnelOrigin = $null
    for ($i = 0; $i -lt 50; $i++) {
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

    $env:WHATSAPP_ENABLED = "true"
    $env:WHATSAPP_PROVIDER = "twilio"
    $env:WHATSAPP_SANDBOX = "true"
    $env:WHATSAPP_SEND_IMAGES = "true"
    $env:WHATSAPP_PUBLIC_BASE_URL = $TunnelOrigin
    $env:WHATSAPP_TWILIO_WEBHOOK_URL = $WebhookUrl
    $env:WHATSAPP_PUBLIC_MEDIA_BASE_URL = $TunnelOrigin
    foreach ($k in @(
        "WHATSAPP_ENABLED",
        "WHATSAPP_PROVIDER",
        "WHATSAPP_SANDBOX",
        "WHATSAPP_SEND_IMAGES",
        "WHATSAPP_PUBLIC_BASE_URL",
        "WHATSAPP_TWILIO_WEBHOOK_URL",
        "WHATSAPP_PUBLIC_MEDIA_BASE_URL"
    )) {
        if (-not $LoadedVars.Contains($k)) { [void]$LoadedVars.Add($k) }
    }

    Write-Host "[wa-session] Starting backend on http://127.0.0.1:8000 ..."
    $BackendProc = Start-Process -FilePath $PythonExe `
        -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000") `
        -WorkingDirectory $BackendDir `
        -RedirectStandardOutput $BackendOut -RedirectStandardError $BackendErr `
        -NoNewWindow -PassThru

    # Startup self-check: wait for /health -> 200 and verify signature-expectation log line.
    $healthy = $false
    for ($i = 0; $i -lt 40; $i++) {
        Start-Sleep -Milliseconds 500
        if ($BackendProc.HasExited) {
            $errText = if (Test-Path $BackendErr) { Get-Content $BackendErr -Raw -ErrorAction SilentlyContinue } else { "" }
            throw "Backend exited during startup (code=$($BackendProc.ExitCode)).`n$errText"
        }
        try {
            $resp = Invoke-WebRequest -Uri "http://127.0.0.1:8000/health" -TimeoutSec 2 -ErrorAction Stop
            if ($resp.StatusCode -eq 200) {
                $healthy = $true
                break
            }
        } catch {
            # Keep waiting until backend listens
        }
    }
    if (-not $healthy) {
        throw "Backend failed /health startup self-check within 20s."
    }

    $logText = ""
    if (Test-Path $BackendOut) { $logText += (Get-Content $BackendOut -Raw -ErrorAction SilentlyContinue) }
    if (Test-Path $BackendErr) { $logText += (Get-Content $BackendErr -Raw -ErrorAction SilentlyContinue) }
    $expectedUrlLine = "<not logged>"
    if ($logText -match "WhatsApp webhook signature expects URL=([^\s]+)") {
        $expectedUrlLine = $matches[1]
    }

    Write-Host ""
    Write-Host "============================================================"
    Write-Host "WHATSAPP DEMO SESSION READY (Twilio Sandbox = DEMO ONLY)"
    Write-Host "Tunnel Origin                : $TunnelOrigin"
    Write-Host "Paste into Twilio Sandbox    : $WebhookUrl"
    Write-Host "Signature validation expects : $expectedUrlLine"
    if ($expectedUrlLine -ne $WebhookUrl) {
        Write-Warning "MISMATCH between backend expected URL ($expectedUrlLine) and tunnel URL ($WebhookUrl)!"
    }
    Write-Host ""
    Write-Host "Twilio Console -> Messaging -> Try it out -> Send a WhatsApp message -> Sandbox settings"
    Write-Host "  'When a message comes in' (HTTP POST): $WebhookUrl -> Save"
    Write-Host "Press Ctrl+C to stop both processes & clear session env vars."
    Write-Host "============================================================"
    Write-Host ""

    # Monitor processes, stream backend log tail, and warn loudly if tunnel URL ever changes.
    $backendPos = 0
    while (-not $BackendProc.HasExited -and -not $TunnelProc.HasExited) {
        Start-Sleep -Seconds 2
        $tNow = ""
        if (Test-Path $TunnelOut) { $tNow += (Get-Content $TunnelOut -Raw -ErrorAction SilentlyContinue) }
        if (Test-Path $TunnelErr) { $tNow += (Get-Content $TunnelErr -Raw -ErrorAction SilentlyContinue) }
        $allMatches = [regex]::Matches($tNow, "https://[a-z0-9-]+\.trycloudflare\.com")
        foreach ($m in $allMatches) {
            if ($m.Value -ne $TunnelOrigin) {
                Write-Warning "TUNNEL URL CHANGED while running ($TunnelOrigin -> $($m.Value))! Restart scripts\wa_session.ps1 and re-paste the new URL in Twilio Console."
                $TunnelOrigin = $m.Value
            }
        }
        if (Test-Path $BackendErr) {
            $lines = Get-Content $BackendErr -ErrorAction SilentlyContinue
            if ($lines -and $lines.Count -gt $backendPos) {
                $lines[$backendPos..($lines.Count - 1)] | ForEach-Object { Write-Host "[backend] $_" }
                $backendPos = $lines.Count
            }
        }
    }
}
finally {
    Write-Host "`n[wa-session] Stopping processes and clearing session env vars..."
    if ($BackendProc -and -not $BackendProc.HasExited) { Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue }
    if ($TunnelProc -and -not $TunnelProc.HasExited) { Stop-Process -Id $TunnelProc.Id -Force -ErrorAction SilentlyContinue }
    foreach ($varName in $LoadedVars) {
        Remove-Item -Path "Env:$varName" -ErrorAction SilentlyContinue
    }
    Remove-Item -Path $TunnelOut, $TunnelErr, $BackendOut, $BackendErr -Force -ErrorAction SilentlyContinue
    Write-Host "[wa-session] Stopped cleanly. Session env vars cleared."
}
