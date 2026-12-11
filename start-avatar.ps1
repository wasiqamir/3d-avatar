# Start Avatar stack in separate persistent windows (survives Cursor closing).
# Reads paths from .env (see .env.example).
# Viewer: http://127.0.0.1:5173/
# API:    http://127.0.0.1:8787/api/health
# Ollama: http://127.0.0.1:11434

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$ViewerDir = Join-Path $Root "viewer"
$VoiceDir = Join-Path $Root "voice"
$EnvFile = Join-Path $Root ".env"

function Import-DotEnv([string]$Path) {
  if (-not (Test-Path $Path)) { return }
  Get-Content $Path | ForEach-Object {
    $line = $_.Trim()
    if (-not $line -or $line.StartsWith("#") -or ($line -notmatch "=")) { return }
    $key, $val = $line.Split("=", 2)
    $key = $key.Trim()
    $val = $val.Trim().Trim('"').Trim("'")
    if ($key) { Set-Item -Path "Env:$key" -Value $val }
  }
}

Import-DotEnv $EnvFile

$Python = if ($env:PYTHON_EXE) { $env:PYTHON_EXE } else { "E:\avatar-ai\whisper\.venv\Scripts\python.exe" }
$OllamaExe = if ($env:OLLAMA_EXE) { $env:OLLAMA_EXE } else { "E:\avatar-ai\ollama\ollama.exe" }
$OllamaDir = Split-Path $OllamaExe
$OllamaModels = if ($env:OLLAMA_MODELS) { $env:OLLAMA_MODELS } else { "E:\avatar-ai\ollama\models" }
$OllamaUrl = if ($env:OLLAMA_URL) { $env:OLLAMA_URL } else { "http://127.0.0.1:11434" }
$OllamaModel = if ($env:OLLAMA_MODEL) { $env:OLLAMA_MODEL } else { "llama3.2:1b" }
$OllamaFallback = if ($env:OLLAMA_MODEL_FALLBACK) { $env:OLLAMA_MODEL_FALLBACK } else { "llama3.2:3b" }
$HearingHost = if ($env:HEARING_HOST) { $env:HEARING_HOST } else { "127.0.0.1" }
$HearingPort = if ($env:HEARING_PORT) { [int]$env:HEARING_PORT } else { 8787 }
$ViewerPort = if ($env:VIEWER_PORT) { [int]$env:VIEWER_PORT } else { 5173 }

function Test-Port([int]$Port) {
  try {
    $c = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
      Select-Object -First 1
    return $null -ne $c
  } catch {
    return $false
  }
}

function Test-OllamaReady {
  try {
    Invoke-RestMethod -Uri "$OllamaUrl/api/tags" -TimeoutSec 2 | Out-Null
    return $true
  } catch {
    return $false
  }
}

function Ensure-Ollama {
  if (Test-OllamaReady) {
    Write-Host "Ollama already ready on $OllamaUrl" -ForegroundColor Green
    return
  }
  if (-not (Test-Path $OllamaExe)) {
    throw "Ollama not found at $OllamaExe. Set OLLAMA_EXE in .env"
  }

  Write-Host "Starting Ollama in a persistent window..." -ForegroundColor Yellow
  $ollamaCmd = @"
`$Host.UI.RawUI.WindowTitle = 'Avatar Ollama'
`$env:OLLAMA_MODELS = '$OllamaModels'
Set-Location '$OllamaDir'
Write-Host 'Ollama serve starting (keep this window open for replies)...' -ForegroundColor Cyan
& '$OllamaExe' serve
Write-Host 'Ollama exited. Press Enter to close.' -ForegroundColor Red
Read-Host
"@
  Start-Process powershell -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $ollamaCmd)

  $deadline = (Get-Date).AddSeconds(45)
  while ((Get-Date) -lt $deadline) {
    if (Test-OllamaReady) {
      Write-Host "Ollama is ready." -ForegroundColor Green
      return
    }
    Start-Sleep -Milliseconds 700
  }
  throw "Ollama did not become ready at $OllamaUrl within 45s. Check the Ollama window."
}

Write-Host "=== 3D Avatar starter ===" -ForegroundColor Cyan

if (-not (Test-Path $ViewerDir)) { throw "Missing viewer folder: $ViewerDir" }
if (-not (Test-Path (Join-Path $VoiceDir "transcribe_server.py"))) {
  throw "Missing API script: $VoiceDir\transcribe_server.py"
}
if (-not (Test-Path $Python)) { throw "Missing Python venv: $Python (set PYTHON_EXE in .env)" }
if (-not (Test-Path $EnvFile)) {
  Write-Host "Warning: no .env found. Copy .env.example to .env" -ForegroundColor Yellow
}

Ensure-Ollama

if (Test-Port $HearingPort) {
  Write-Host "API already running on :$HearingPort" -ForegroundColor Green
} else {
  Write-Host "Starting Avatar API ($HearingPort)..." -ForegroundColor Yellow
  $apiCmd = @"
`$Host.UI.RawUI.WindowTitle = 'Avatar API :$HearingPort'
`$env:OLLAMA_MODELS = '$OllamaModels'
`$env:OLLAMA_MODEL = '$OllamaModel'
`$env:OLLAMA_MODEL_FALLBACK = '$OllamaFallback'
`$env:OLLAMA_URL = '$OllamaUrl'
`$env:HEARING_HOST = '$HearingHost'
`$env:HEARING_PORT = '$HearingPort'
Set-Location '$VoiceDir'
Write-Host 'Avatar AI API starting...' -ForegroundColor Cyan
& '$Python' 'transcribe_server.py'
Write-Host 'API exited. Press Enter to close.' -ForegroundColor Red
Read-Host
"@
  Start-Process powershell -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $apiCmd)
}

if (Test-Port $ViewerPort) {
  Write-Host "Viewer already running on :$ViewerPort" -ForegroundColor Green
} else {
  Write-Host "Starting Avatar Viewer ($ViewerPort)..." -ForegroundColor Yellow
  $viewerCmd = @"
`$Host.UI.RawUI.WindowTitle = 'Avatar Viewer :$ViewerPort'
Set-Location '$ViewerDir'
Write-Host 'Vite viewer starting...' -ForegroundColor Cyan
npm run dev
Write-Host 'Viewer exited. Press Enter to close.' -ForegroundColor Red
Read-Host
"@
  Start-Process powershell -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $viewerCmd)
}

$viewerUrl = "http://127.0.0.1:$ViewerPort/"
Write-Host ""
Write-Host "Open: $viewerUrl" -ForegroundColor Green
Write-Host "Use start-avatar.bat so Ollama + API + Viewer start together." -ForegroundColor DarkGray
Write-Host "Leave the console windows open. Stop with stop-avatar.bat" -ForegroundColor DarkGray

Start-Sleep -Seconds 3
try {
  Start-Process $viewerUrl
} catch {
  # ignore if browser open fails
}
