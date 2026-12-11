# Start only Ollama (for replies) in a persistent window.
# Reads OLLAMA_* from .env

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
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

$OllamaExe = if ($env:OLLAMA_EXE) { $env:OLLAMA_EXE } else { "E:\avatar-ai\ollama\ollama.exe" }
$OllamaDir = Split-Path $OllamaExe
$OllamaModels = if ($env:OLLAMA_MODELS) { $env:OLLAMA_MODELS } else { "E:\avatar-ai\ollama\models" }
$OllamaUrl = if ($env:OLLAMA_URL) { $env:OLLAMA_URL } else { "http://127.0.0.1:11434" }

function Test-OllamaReady {
  try {
    Invoke-RestMethod -Uri "$OllamaUrl/api/tags" -TimeoutSec 2 | Out-Null
    return $true
  } catch {
    return $false
  }
}

if (Test-OllamaReady) {
  Write-Host "Ollama already ready on $OllamaUrl" -ForegroundColor Green
  exit 0
}
if (-not (Test-Path $OllamaExe)) { throw "Missing $OllamaExe (set OLLAMA_EXE in .env)" }

$cmd = @"
`$Host.UI.RawUI.WindowTitle = 'Avatar Ollama'
`$env:OLLAMA_MODELS = '$OllamaModels'
Set-Location '$OllamaDir'
Write-Host 'Keep this window open while using the avatar.' -ForegroundColor Cyan
& '$OllamaExe' serve
Write-Host 'Ollama exited. Press Enter to close.' -ForegroundColor Red
Read-Host
"@
Start-Process powershell -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd)

$deadline = (Get-Date).AddSeconds(45)
while ((Get-Date) -lt $deadline) {
  if (Test-OllamaReady) {
    Write-Host "Ollama is ready." -ForegroundColor Green
    exit 0
  }
  Start-Sleep -Milliseconds 700
}
throw "Ollama did not become ready at $OllamaUrl"
