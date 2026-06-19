# Daydream — Bridge Server Launcher (by Mina Systems)
# Opens the AI server in a new persistent PowerShell window.
# Leave that window open while you use the C4D plugin.
#
# Usage:
#   .\start_server.ps1

$REPO_DIR = $PSScriptRoot
$PYTHON   = "$REPO_DIR\.venv\Scripts\python.exe"
$SERVER   = "$REPO_DIR\phase3_c4d_bridge_v6.py"

if (-not (Test-Path $PYTHON)) {
    Write-Host ""
    Write-Host "ERROR: Virtual environment not found at $PYTHON" -ForegroundColor Red
    Write-Host "Run .\setup_windows.ps1 first to create the venv." -ForegroundColor Red
    Write-Host ""
    exit 1
}

if (-not (Test-Path $SERVER)) {
    Write-Host ""
    Write-Host "ERROR: Server script not found at $SERVER" -ForegroundColor Red
    Write-Host ""
    exit 1
}

Write-Host ""
Write-Host "Launching Daydream bridge server in a new window..." -ForegroundColor Cyan
Write-Host "Leave that window open while you use the plugin." -ForegroundColor Cyan
Write-Host ""
Write-Host "The server is ready when you see:" -ForegroundColor DarkYellow
Write-Host "  [socket] Listening on localhost:6789" -ForegroundColor DarkYellow
Write-Host ""
Write-Host "To stop the server: close the window that just opened." -ForegroundColor DarkYellow
Write-Host ""

Start-Process powershell -ArgumentList "-NoExit", "-Command", "& '$PYTHON' '$SERVER' '--server'"
