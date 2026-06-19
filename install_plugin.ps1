# Daydream — Cinema 4D Plugin Installer (standalone)
# Deploys the compiled plugin bundle to your C4D preferences folder.
# Use this after a `git pull` to update the plugin without re-running full setup.
#
# Usage:
#   .\install_plugin.ps1

$REPO_DIR = $PSScriptRoot
$PLUGIN_SRC_DIR = "$REPO_DIR\plugin\daydream"
$PLUGIN_CORE = "$PLUGIN_SRC_DIR\daydream_core.cp311-win_amd64.pyd"

if (-not (Test-Path $PLUGIN_CORE)) {
    Write-Host ""
    Write-Host "ERROR: Compiled plugin core not found at $PLUGIN_CORE" -ForegroundColor Red
    Write-Host "Make sure you're running this from the Daydream directory." -ForegroundColor Red
    Write-Host ""
    exit 1
}

Write-Host ""
Write-Host "Detecting Cinema 4D preferences folder..." -ForegroundColor Cyan

$maxonRoot = "$env:APPDATA\Maxon"
if (-not (Test-Path $maxonRoot)) {
    Write-Host ""
    Write-Host "ERROR: $maxonRoot does not exist." -ForegroundColor Red
    Write-Host "Install Cinema 4D and launch it at least once before running this." -ForegroundColor Red
    Write-Host ""
    exit 1
}

$c4dPrefsDir = $null
$c4dVersion = $null
# Try C4D 2025 first (primary supported), then 2026, then 2024
foreach ($version in @("2025", "2026", "2024")) {
    $matches = Get-ChildItem -Path $maxonRoot -Directory -Filter "Maxon Cinema 4D ${version}_*" -ErrorAction SilentlyContinue
    if ($matches) {
        $c4dPrefsDir = $matches[0].FullName
        $c4dVersion = $version
        break
    }
}

if (-not $c4dPrefsDir) {
    Write-Host ""
    Write-Host "ERROR: Could not find Cinema 4D preferences folder." -ForegroundColor Red
    Write-Host "Looked under: $maxonRoot" -ForegroundColor Red
    Write-Host ""
    Write-Host "Make sure Cinema 4D 2025 is installed and has been launched at least once." -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Folders found under Maxon:" -ForegroundColor Yellow
    Get-ChildItem -Path $maxonRoot -Directory -ErrorAction SilentlyContinue | ForEach-Object {
        Write-Host "  $($_.Name)" -ForegroundColor Yellow
    }
    Write-Host ""
    exit 1
}

Write-Host "Found Cinema 4D $c4dVersion"
Write-Host "  Prefs: $c4dPrefsDir"

$c4dPluginDir = "$c4dPrefsDir\plugins\daydream"

New-Item -ItemType Directory -Force -Path $c4dPluginDir | Out-Null
Copy-Item "$PLUGIN_SRC_DIR\*" $c4dPluginDir -Recurse -Force

Write-Host ""
Write-Host "Plugin deployed!" -ForegroundColor Green
Write-Host "  Target: $c4dPluginDir"
Write-Host ""
Write-Host "Next step: Restart Cinema 4D (fully quit and relaunch)." -ForegroundColor Cyan
Write-Host "Then open Extensions > Daydream." -ForegroundColor Cyan
Write-Host ""

if ($c4dVersion -ne "2025") {
    Write-Host "NOTE: You're on C4D $c4dVersion. Only 2025 is officially supported." -ForegroundColor DarkYellow
    Write-Host "      The plugin may load but behavior could differ. Please report issues." -ForegroundColor DarkYellow
    Write-Host ""
}
