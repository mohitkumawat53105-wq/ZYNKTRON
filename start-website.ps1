<#
MavRoutiq website launcher (Windows PowerShell).

Starts everything needed to open MavRoutiq from any device:

    powershell -ExecutionPolicy Bypass -File .\start-website.ps1
    .\start-website.ps1 -NoTunnel     # local + LAN only, no public URL
    .\start-website.ps1 -Stop         # stop the API and the tunnel
    .\start-website.ps1 -Rebuild      # force a fresh frontend build first

What it does, in order:
  1. Builds frontend/dist if missing (the API serves it - one port, one origin).
  2. Starts Ollama if it is not already listening on 11434.
  3. Starts the API on 0.0.0.0:8000 if it is not already listening.
  4. Starts a public tunnel and prints the URL:
       - NGROK_AUTHTOKEN + NGROK_DOMAIN in .env -> a PERMANENT ngrok URL
         (free account: https://dashboard.ngrok.com -> Your Authtoken and
          a free static dev domain). Same address on every run.
       - otherwise -> free Cloudflare quick tunnel; the URL changes each run.

Ollama and the API are started detached and keep running after this window
closes; only the tunnel belongs to this window (Ctrl+C ends the public URL).
Logs land in tools\logs\.

NOTE: keep this file ASCII-only. Windows PowerShell 5.1 reads scripts as
ANSI unless they carry a UTF-8 BOM, and non-ASCII characters inside strings
break parsing.
#>

param(
    [switch]$NoTunnel,
    [switch]$Stop,
    [switch]$Rebuild
)

$ErrorActionPreference = 'Stop'
$Root   = $PSScriptRoot
$Tools  = Join-Path $Root 'tools'
$Logs   = Join-Path $Tools 'logs'
$VenvPy = Join-Path $Root '.venv\Scripts\python.exe'
New-Item -ItemType Directory -Force -Path $Logs | Out-Null

function Get-PortListener([int]$port) {
    Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue |
        Select-Object -First 1
}

function Read-EnvValue([string]$name) {
    $file = Join-Path $Root '.env'
    if (-not (Test-Path $file)) { return $null }
    foreach ($line in (Get-Content $file)) {
        if ($line -match "^\s*$([regex]::Escape($name))\s*=\s*(.*)$") {
            $value = $Matches[1].Trim().Trim('"').Trim("'")
            if ($value -and $value -notmatch '^<') { return $value }
        }
    }
    return $null
}

function Wait-ForHealth([string]$url, [int]$tries = 40) {
    for ($i = 0; $i -lt $tries; $i++) {
        try {
            $r = Invoke-RestMethod -Uri $url -TimeoutSec 2
            if ($r.status) { return $true }
        } catch { Start-Sleep -Milliseconds 750 }
    }
    return $false
}

function Get-LanIp {
    $ip = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
        Select-Object -First 1 -ExpandProperty IPAddress
    if ($ip) { return $ip } else { return '<your-PC-IP>' }
}

function Get-Binary([string]$name, [string]$zipUrl, [string]$exeRelPath) {
    $exe = Join-Path $Tools $exeRelPath
    if (Test-Path $exe) { return $exe }
    Write-Host "Downloading $name..." -ForegroundColor Cyan
    $zip = Join-Path $Tools "$name.zip"
    Invoke-WebRequest -Uri $zipUrl -OutFile $zip -TimeoutSec 300
    Expand-Archive -Path $zip -DestinationPath $Tools -Force
    Remove-Item $zip -Force
    if (-not (Test-Path $exe)) { throw "$name download did not produce $exe" }
    return $exe
}

# --- -Stop: end what this script manages --------------------------------
if ($Stop) {
    $p = Get-PortListener 8000
    if ($p) { Stop-Process -Id $p.OwningProcess -Force; Write-Host "API (8000) stopped." }
    foreach ($proc in @('cloudflared', 'ngrok')) {
        Get-Process $proc -ErrorAction SilentlyContinue | ForEach-Object {
            Stop-Process -Id $_.Id -Force
            Write-Host "$proc (public tunnel) stopped."
        }
    }
    Write-Host "Ollama was left running (stop it from the Ollama tray icon if desired)."
    Write-Host "The Vite dev server (5173), if open in another terminal, was left running too."
    exit 0
}

# --- 1. Frontend build (the API serves it from the same origin) --------
$distIndex = Join-Path $Root 'frontend\dist\index.html'
if ($Rebuild -or -not (Test-Path $distIndex)) {
    Write-Host "Building the React dashboard (frontend/dist)..." -ForegroundColor Cyan
    Push-Location (Join-Path $Root 'frontend')
    try {
        & npm.cmd run build
        if ($LASTEXITCODE -ne 0) { throw "frontend build failed (exit $LASTEXITCODE)" }
    } finally { Pop-Location }
    if (-not (Test-Path $distIndex)) { throw "build finished but $distIndex is missing" }
}

# --- 2. Ollama (local model) -------------------------------------------
if (Get-PortListener 11434) {
    Write-Host "Ollama already running (11434)." -ForegroundColor DarkGray
} else {
    $ollama = Get-Command ollama -ErrorAction SilentlyContinue
    if (-not $ollama) { Write-Warning "Ollama not found on PATH - the local model target will be unavailable." }
    else {
        Write-Host "Starting Ollama..." -ForegroundColor Cyan
        Start-Process -FilePath $ollama.Source -ArgumentList 'serve' -WindowStyle Hidden `
            -RedirectStandardOutput (Join-Path $Logs 'ollama.log') `
            -RedirectStandardError  (Join-Path $Logs 'ollama.err.log')
        foreach ($i in 1..30) {
            if (Get-PortListener 11434) { break }
            Start-Sleep -Milliseconds 800
        }
        if (Get-PortListener 11434) { Write-Host "Ollama is up." }
        else { Write-Warning "Ollama did not come up - see tools\logs\ollama.err.log" }
    }
}

# --- 3. API (also serves the built dashboard on port 8000) -------------
if (Get-PortListener 8000) {
    Write-Host "API already running (8000)." -ForegroundColor DarkGray
} else {
    $python = if (Test-Path $VenvPy) { $VenvPy } else { 'python' }
    Write-Host "Starting the MavRoutiq API on 0.0.0.0:8000..." -ForegroundColor Cyan
    Start-Process -FilePath $python -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '0.0.0.0', '--port', '8000') `
        -WorkingDirectory $Root -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $Logs 'api.log') `
        -RedirectStandardError  (Join-Path $Logs 'api.err.log')
    if (-not (Wait-ForHealth 'http://127.0.0.1:8000/health')) {
        throw "API did not become healthy - see tools\logs\api.err.log"
    }
    Write-Host "API is healthy."
}

$lan  = Get-LanIp
$urls = @(
    "Website (this PC)  : http://localhost:8000",
    "LAN (other devices): http://${lan}:8000",
    "API docs           : http://localhost:8000/docs"
)

# --- 4. Public tunnel --------------------------------------------------
$publicUrl = $null
if (-not $NoTunnel) {
    # This script owns the tunnel: replace any stray one so its URL is known.
    foreach ($proc in @('cloudflared', 'ngrok')) {
        Get-Process $proc -ErrorAction SilentlyContinue | ForEach-Object {
            Write-Host "Stopping existing $proc tunnel (replacing it)..." -ForegroundColor DarkGray
            Stop-Process -Id $_.Id -Force
            Start-Sleep -Milliseconds 500
        }
    }

    $token  = Read-EnvValue 'NGROK_AUTHTOKEN'
    $domain = Read-EnvValue 'NGROK_DOMAIN'

    if ($token -and $domain) {
        # Permanent URL: free static ngrok dev domain, same on every run.
        $ngrok = Get-Binary 'ngrok' 'https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-windows-amd64.zip' 'ngrok.exe'
        Write-Host "Starting ngrok static tunnel on $domain ..." -ForegroundColor Cyan
        Start-Process -FilePath $ngrok -ArgumentList @('http', '8000', '--url', $domain, '--authtoken', $token) `
            -WindowStyle Hidden `
            -RedirectStandardOutput (Join-Path $Logs 'ngrok.log') `
            -RedirectStandardError  (Join-Path $Logs 'ngrok.err.log')
        foreach ($i in 1..30) {
            try {
                $t = Invoke-RestMethod -Uri 'http://127.0.0.1:4040/api/tunnels' -TimeoutSec 2
                if ($t.tunnels -and $t.tunnels[0].public_url) { $publicUrl = $t.tunnels[0].public_url; break }
            } catch { Start-Sleep -Milliseconds 1000 }
        }
        if (-not $publicUrl) { Write-Warning "ngrok started but no URL yet - check tools\logs\ngrok.err.log (bad authtoken?)" }
    } else {
        # Free Cloudflare quick tunnel: no account, but the URL changes each run.
        $cf = Get-Binary 'cloudflared' 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe' 'cloudflared.exe'
        $cfErr = Join-Path $Logs 'cloudflared.err.log'
        Remove-Item $cfErr -ErrorAction SilentlyContinue
        Write-Host "Starting Cloudflare quick tunnel (URL changes each run)..." -ForegroundColor Cyan
        Start-Process -FilePath $cf -ArgumentList @('tunnel', '--url', 'http://localhost:8000', '--no-autoupdate') `
            -WindowStyle Hidden `
            -RedirectStandardOutput (Join-Path $Logs 'cloudflared.log') `
            -RedirectStandardError  $cfErr
        foreach ($i in 1..40) {
            if (Test-Path $cfErr) {
                $m = Select-String -Path $cfErr -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' -ErrorAction SilentlyContinue | Select-Object -First 1
                if ($m) { $publicUrl = $m.Matches[0].Value; break }
            }
            Start-Sleep -Milliseconds 1000
        }
        if (-not $publicUrl) { Write-Warning "Tunnel started but no URL yet - check tools\logs\cloudflared.err.log" }
    }
}

# --- 5. Summary --------------------------------------------------------
Write-Host ""
Write-Host "============================================================" -ForegroundColor Green
Write-Host " MavRoutiq is up"
Write-Host "============================================================" -ForegroundColor Green
$urls | ForEach-Object { Write-Host " $_" }
if ($publicUrl) {
    $kind = if ($token -and $domain) { 'permanent ngrok URL' } else { 'quick tunnel - changes if you re-run this script' }
    Write-Host " Public URL         : $publicUrl  ($kind)"
} elseif (-not $NoTunnel) {
    Write-Host " Public URL         : none (see warnings above)"
}
Write-Host "============================================================" -ForegroundColor Green
Write-Host ""
Write-Host "Keys stay in .env on this PC; the browser never sees them." -ForegroundColor DarkGray

if ($publicUrl -and -not $NoTunnel) {
    Write-Host ""
    Write-Host "Tunnel running - keep this window open (Ctrl+C ends the public URL)." -ForegroundColor Yellow
    Write-Host "The API and Ollama keep running even if you close it."
    # Stay attached to the tunnel process so Ctrl+C ends it cleanly.
    $tunnelProc = if ($token -and $domain) { 'ngrok' } else { 'cloudflared' }
    Wait-Process -Name $tunnelProc -ErrorAction SilentlyContinue
}
