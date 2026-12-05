$ErrorActionPreference = "Stop"

$Root = $PSScriptRoot
$CfgPath = Join-Path $Root "config.json"
$Py = "python"
$ComfyUrl = "http://127.0.0.1:8188"
$Port = "7865"

if (Test-Path $CfgPath) {
    try {
        $cfg = Get-Content $CfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($cfg.python_path -and (Test-Path $cfg.python_path)) { $Py = $cfg.python_path }
        if ($cfg.comfy_url) { $ComfyUrl = $cfg.comfy_url.TrimEnd("/") }
        if ($cfg.port) { $Port = [string]$cfg.port }
    } catch {
        Write-Host "[WARN] Failed to parse config.json, using default settings." -ForegroundColor Yellow
    }
}

if ($env:FORGEPAD_PYTHON) { $Py = $env:FORGEPAD_PYTHON }
if ($env:COMFY_URL) { $ComfyUrl = $env:COMFY_URL.TrimEnd("/") }
if ($env:FORGEPAD_PORT) { $Port = $env:FORGEPAD_PORT }

Write-Host "=== ComfyUI ForgePad ===" -ForegroundColor Cyan

try {
    $null = Invoke-RestMethod -Uri "$ComfyUrl/system_stats" -TimeoutSec 2
    Write-Host "[OK] ComfyUI backend is online at $ComfyUrl" -ForegroundColor Green
} catch {
    Write-Host "[WARN] Cannot reach ComfyUI at $ComfyUrl" -ForegroundColor Yellow
    Write-Host "       Please start your ComfyUI server first; ForgePad will auto-reconnect once ready." -ForegroundColor Yellow
}

$ips = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object {
    $_.InterfaceAlias -notlike "*Loopback*" -and $_.IPAddress -notlike "169.254.*" -and $_.IPAddress -notlike "198.18.*"
} | Select-Object -ExpandProperty IPAddress

Write-Host ""
Write-Host "Live Preview : Enabled automatically (per-prompt latent2rgb)" -ForegroundColor Cyan
Write-Host "Local URL    : http://127.0.0.1:$Port" -ForegroundColor White
foreach ($ip in $ips) {
    Write-Host "iPad / LAN   : http://${ip}:$Port" -ForegroundColor Green
}
Write-Host "Press Ctrl+C to stop ForgePad." -ForegroundColor DarkGray
Write-Host ""

$Server = Join-Path $Root "server.py"
& $Py $Server
