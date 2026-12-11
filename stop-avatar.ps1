# Stop Avatar viewer (5173) and API (8787). Leaves Ollama running.

$ErrorActionPreference = "SilentlyContinue"

function Stop-Port([int]$Port, [string]$Label) {
  $conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
  if (-not $conns) {
    Write-Host "$Label (:$Port) not running." -ForegroundColor DarkGray
    return
  }
  $pids = $conns | Select-Object -ExpandProperty OwningProcess -Unique
  foreach ($procId in $pids) {
    try {
      $p = Get-Process -Id $procId -ErrorAction Stop
      Write-Host "Stopping $Label PID $procId ($($p.ProcessName))..." -ForegroundColor Yellow
      Stop-Process -Id $procId -Force
    } catch {
      Write-Host "Could not stop PID $procId" -ForegroundColor DarkYellow
    }
  }
}

Write-Host "=== 3D Avatar stopper ===" -ForegroundColor Cyan
Stop-Port 5173 "Viewer"
Stop-Port 8787 "API"
Write-Host "Done. Ollama was left running." -ForegroundColor Green
