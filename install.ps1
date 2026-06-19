# Daydream -- Bootstrap Installer (by Mina Systems)
# ==================================================
# One-shot installer you can run from a fresh PowerShell prompt via:
#
#   iwr -useb https://raw.githubusercontent.com/kennethrobin/daydream-release/main/install.ps1 | iex
#
# Does the following:
#   1. Checks prerequisites (Python 3.10+, Git, NVIDIA driver)
#   2. Offers to install missing ones via winget (if available)
#   3. Clones kennethrobin/daydream-release to %USERPROFILE%\daydream
#      (override with $env:DAYDREAM_INSTALL_DIR before running)
#   4. Runs setup_windows.ps1 inside the clone
#   5. Prints next-step instructions
#
# Safe to re-run: if the clone already exists, it will offer to update.

$ErrorActionPreference = "Stop"

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

$REPO_URL     = "https://github.com/kennethrobin/daydream-release.git"
$RAW_BASE_URL = "https://raw.githubusercontent.com/kennethrobin/daydream-release/main"
$DEFAULT_DIR  = Join-Path $env:USERPROFILE "daydream"
$INSTALL_DIR  = if ($env:DAYDREAM_INSTALL_DIR) { $env:DAYDREAM_INSTALL_DIR } else { $DEFAULT_DIR }

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

function Write-Banner {
    Write-Host ""
    Write-Host "==========================================" -ForegroundColor Cyan
    Write-Host "  Daydream -- Quick Install" -ForegroundColor Cyan
    Write-Host "  by Mina Systems" -ForegroundColor DarkCyan
    Write-Host "==========================================" -ForegroundColor Cyan
    Write-Host ""
}

function Write-Step($n, $total, $msg) {
    Write-Host ""
    Write-Host "[$n/$total] $msg" -ForegroundColor Yellow
}

function Test-Command($name) {
    return [bool](Get-Command $name -ErrorAction SilentlyContinue)
}

function Get-PythonCommand {
    # Returns an array of 1-2 strings (command + optional arg) or $null
    foreach ($candidate in @("py -3.13", "py -3.12", "py -3.11", "py -3.10", "py -3", "python")) {
        $parts = $candidate -split ' '
        try {
            $version = & $parts[0] $parts[1..($parts.Count - 1)] --version 2>&1
            if ($LASTEXITCODE -eq 0 -and $version -match "Python 3\.(1[0-9]|[2-9][0-9])") {
                return $parts
            }
        } catch {}
    }
    return $null
}

function Invoke-Winget($pkgId, $label) {
    if (-not (Test-Command "winget")) {
        Write-Host "      winget is not available on this system." -ForegroundColor Yellow
        return $false
    }
    Write-Host "      Installing $label via winget..." -ForegroundColor Cyan
    winget install --id $pkgId --exact --silent --accept-source-agreements --accept-package-agreements
    if ($LASTEXITCODE -eq 0) {
        Write-Host "      $label installed." -ForegroundColor Green
        return $true
    }
    Write-Host "      winget install failed (exit $LASTEXITCODE)." -ForegroundColor Red
    return $false
}

function Open-DownloadPage($url, $label) {
    Write-Host "      Opening $label download page: $url" -ForegroundColor Yellow
    Start-Process $url
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

Write-Banner

Write-Host "This will install Daydream to:" -ForegroundColor White
Write-Host "  $INSTALL_DIR" -ForegroundColor Cyan
Write-Host ""
Write-Host "What happens next:" -ForegroundColor White
Write-Host "  1. Check prerequisites (Python, Git, NVIDIA)"
Write-Host "  2. Clone the repository (or update if already present)"
Write-Host "  3. Install Python dependencies (~3 GB download)"
Write-Host "  4. Deploy the plugin to Cinema 4D"
Write-Host "  5. Create Start Menu shortcuts"
Write-Host ""
Write-Host "Press Enter to continue, or Ctrl-C to abort." -ForegroundColor DarkYellow
Read-Host | Out-Null

# --- Step 1: Prereq check ---
Write-Step 1 5 "Checking prerequisites..."

$missing = @()

# Python
$pythonCmd = Get-PythonCommand
if ($pythonCmd) {
    $parts = $pythonCmd
    $ver = & $parts[0] $parts[1..($parts.Count - 1)] --version 2>&1
    Write-Host "      Python: $ver" -ForegroundColor Green
} else {
    Write-Host "      Python 3.10+ NOT FOUND" -ForegroundColor Red
    $missing += "python"
}

# Git
if (Test-Command "git") {
    $gitVer = (git --version) 2>&1
    Write-Host "      Git: $gitVer" -ForegroundColor Green
} else {
    Write-Host "      Git NOT FOUND" -ForegroundColor Red
    $missing += "git"
}

# NVIDIA driver
if (Test-Command "nvidia-smi") {
    $nvidiaOutput = (nvidia-smi --query-gpu=driver_version,name --format=csv,noheader) 2>&1
    Write-Host "      NVIDIA: $nvidiaOutput" -ForegroundColor Green
} else {
    Write-Host "      nvidia-smi NOT FOUND (NVIDIA driver 550+ required)" -ForegroundColor Red
    $missing += "nvidia"
}

if ($missing.Count -gt 0) {
    Write-Host ""
    Write-Host "Missing prerequisites: $($missing -join ', ')" -ForegroundColor Yellow
    Write-Host ""

    if ($missing -contains "nvidia") {
        Write-Host "The NVIDIA driver has to be installed manually (can't do this automatically)." -ForegroundColor Yellow
        Open-DownloadPage "https://www.nvidia.com/Download/index.aspx" "NVIDIA driver"
        Write-Host ""
        Write-Host "Install the driver, reboot, then re-run this script." -ForegroundColor Yellow
        exit 1
    }

    $installChoice = Read-Host "Install Python and/or Git via winget? (Y/n)"
    if ($installChoice -eq "" -or $installChoice -eq "y" -or $installChoice -eq "Y") {
        $wingetOk = $true
        if ($missing -contains "python") {
            if (-not (Invoke-Winget "Python.Python.3.13" "Python 3.13")) {
                $wingetOk = $false
                Open-DownloadPage "https://www.python.org/downloads/" "Python"
            }
        }
        if ($missing -contains "git") {
            if (-not (Invoke-Winget "Git.Git" "Git")) {
                $wingetOk = $false
                Open-DownloadPage "https://git-scm.com/download/win" "Git"
            }
        }
        if (-not $wingetOk) {
            Write-Host ""
            Write-Host "Install the missing tools manually, reboot PowerShell, then re-run this script." -ForegroundColor Yellow
            exit 1
        }
        Write-Host ""
        Write-Host "Close this PowerShell window and open a new one so PATH picks up the new installs," -ForegroundColor Yellow
        Write-Host "then re-run this installer." -ForegroundColor Yellow
        exit 0
    } else {
        Write-Host ""
        Write-Host "Install the missing tools, then re-run this script." -ForegroundColor Yellow
        exit 1
    }
}

# --- Step 2: Clone or update ---
Write-Step 2 5 "Preparing repository..."

$parent = Split-Path -Parent $INSTALL_DIR
if (-not (Test-Path $parent)) {
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
}

if (Test-Path $INSTALL_DIR) {
    $gitDir = Join-Path $INSTALL_DIR ".git"
    if (Test-Path $gitDir) {
        Write-Host "      Found existing install at: $INSTALL_DIR" -ForegroundColor Cyan
        $upd = Read-Host "      Update to latest (git pull)? (Y/n)"
        if ($upd -eq "" -or $upd -eq "y" -or $upd -eq "Y") {
            git -C $INSTALL_DIR pull
            if ($LASTEXITCODE -ne 0) {
                Write-Host "      git pull failed. Resolve manually and re-run." -ForegroundColor Red
                exit 1
            }
        } else {
            Write-Host "      Keeping existing version." -ForegroundColor DarkYellow
        }
    } else {
        Write-Host "      ERROR: $INSTALL_DIR exists but is not a git clone." -ForegroundColor Red
        Write-Host "      Move or delete it, or set `$env:DAYDREAM_INSTALL_DIR to a different path." -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "      Cloning $REPO_URL ..." -ForegroundColor Cyan
    git clone $REPO_URL $INSTALL_DIR
    if ($LASTEXITCODE -ne 0) {
        Write-Host "      git clone failed." -ForegroundColor Red
        exit 1
    }
    Write-Host "      Cloned to $INSTALL_DIR" -ForegroundColor Green
}

# --- Step 3: Run setup_windows.ps1 ---
Write-Step 3 5 "Running setup..."

$setupScript = Join-Path $INSTALL_DIR "setup_windows.ps1"
if (-not (Test-Path $setupScript)) {
    Write-Host "      ERROR: setup_windows.ps1 not found at $setupScript" -ForegroundColor Red
    exit 1
}

# Run the setup script in-process so its Write-Host output streams to this console.
& $setupScript
if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne $null) {
    Write-Host "      setup_windows.ps1 exited with code $LASTEXITCODE" -ForegroundColor Red
    exit 1
}

# --- Step 4: Done ---
Write-Step 4 5 "Install complete."

Write-Host ""
Write-Host "==========================================" -ForegroundColor Green
Write-Host "  Daydream is ready to use!" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor White
Write-Host "  1. Open Start Menu -> Daydream -> Daydream Server" -ForegroundColor Cyan
Write-Host "     (this opens a window that needs to stay open while you render;"
Write-Host "      minimize it if you want)"
Write-Host "  2. Launch Cinema 4D 2025"
Write-Host "  3. Extensions -> Daydream"
Write-Host ""
Write-Host "Install folder: $INSTALL_DIR" -ForegroundColor DarkGray
Write-Host ""
