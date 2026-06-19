# Daydream — Windows Setup Script (by Mina Systems)
# Run from the Daydream directory:
#   cd daydream
#   .\setup_windows.ps1
#
# Optional flags:
#   -SkipPrefetch   Skip the final model-weights download (~13 GB).
#                   First render will be slower because models download then.
param(
    [switch]$SkipPrefetch
)

$ErrorActionPreference = "Stop"

$REPO_DIR   = $PSScriptRoot
$VENV       = "$REPO_DIR\.venv"
$PIP        = "$VENV\Scripts\pip.exe"
$PYTHON     = "$VENV\Scripts\python.exe"
$REQUIREMENTS = "$REPO_DIR\requirements-windows.txt"

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  Daydream — Windows Setup (by Mina Systems)" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# --- Prerequisite check: Python ---
Write-Host "[0/7] Checking prerequisites..." -ForegroundColor Yellow
$pythonCmd = $null
foreach ($candidate in @("py -3.13", "py -3.12", "py -3.11", "py -3.10", "py", "python")) {
    $parts = $candidate -split ' '
    try {
        $version = & $parts[0] $parts[1..($parts.Count-1)] --version 2>&1
        if ($LASTEXITCODE -eq 0 -and $version -match "Python 3\.(10|11|12|13)") {
            $pythonCmd = $candidate
            Write-Host "      Found: $version (via '$candidate')"
            break
        }
    } catch {}
}
if (-not $pythonCmd) {
    Write-Host "      ERROR: Python 3.10+ not found." -ForegroundColor Red
    Write-Host "      Install from https://www.python.org/downloads/" -ForegroundColor Red
    Write-Host "      Make sure to check 'Add Python to PATH' during install." -ForegroundColor Red
    exit 1
}

# --- Step 1: Virtual environment ---
Write-Host ""
Write-Host "[1/7] Creating virtual environment..." -ForegroundColor Yellow
if (Test-Path $VENV) {
    Write-Host "      .venv already exists, skipping creation."
} else {
    $parts = $pythonCmd -split ' '
    & $parts[0] $parts[1..($parts.Count-1)] -m venv $VENV
    if ($LASTEXITCODE -ne 0) {
        Write-Host "      ERROR: Failed to create virtual environment." -ForegroundColor Red
        exit 1
    }
    Write-Host "      Done."
}

# Upgrade pip to latest (avoids a lot of install failures)
& $PYTHON -m pip install --upgrade pip --quiet

# --- Step 2: PyTorch with CUDA 12.6 ---
Write-Host ""
Write-Host "[2/7] Installing PyTorch (CUDA 12.6)..." -ForegroundColor Yellow
Write-Host "      This downloads ~2.5GB — first time only."
& $PIP install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu126
if ($LASTEXITCODE -ne 0) {
    Write-Host "      ERROR: PyTorch install failed. Check your internet connection." -ForegroundColor Red
    exit 1
}
Write-Host "      Done."

# --- Step 3: Remaining dependencies ---
Write-Host ""
Write-Host "[3/7] Installing remaining dependencies..." -ForegroundColor Yellow
if (Test-Path $REQUIREMENTS) {
    & $PIP install -r $REQUIREMENTS
} else {
    Write-Host "      requirements-windows.txt not found, using inline list." -ForegroundColor Yellow
    & $PIP install diffusers transformers accelerate safetensors peft huggingface_hub Pillow controlnet-aux opencv-python-headless matplotlib realesrgan basicsr
}
if ($LASTEXITCODE -ne 0) {
    Write-Host "      ERROR: Dependency install failed." -ForegroundColor Red
    exit 1
}
Write-Host "      Done."

# --- Step 4: Detect C4D prefs folder and deploy plugin ---
Write-Host ""
Write-Host "[4/7] Detecting Cinema 4D preferences folder..." -ForegroundColor Yellow
$maxonRoot = "$env:APPDATA\Maxon"
$c4dPrefsDir = $null
# Try C4D 2025 first (primary supported), then 2026, then 2024
foreach ($version in @("2025", "2026", "2024")) {
    $matches = Get-ChildItem -Path $maxonRoot -Directory -Filter "Maxon Cinema 4D ${version}_*" -ErrorAction SilentlyContinue
    if ($matches) {
        $c4dPrefsDir = $matches[0].FullName
        Write-Host "      Found C4D ${version}: $c4dPrefsDir"
        break
    }
}
if (-not $c4dPrefsDir) {
    Write-Host "      WARNING: Could not find Cinema 4D preferences folder." -ForegroundColor Yellow
    Write-Host "      Make sure you've launched Cinema 4D 2025 at least once." -ForegroundColor Yellow
    Write-Host "      Skipping plugin install — run .\install_plugin.ps1 later." -ForegroundColor Yellow
} else {
    $c4dPluginDir = "$c4dPrefsDir\plugins\daydream"
    New-Item -ItemType Directory -Force -Path $c4dPluginDir | Out-Null
    Copy-Item "$REPO_DIR\plugin\daydream\daydream.pyp" "$c4dPluginDir\daydream.pyp" -Force
    Write-Host "      Plugin deployed to: $c4dPluginDir"
}

# --- Step 5: Verify CUDA ---
Write-Host ""
Write-Host "[5/7] Verifying CUDA..." -ForegroundColor Yellow
& $PYTHON -c "import torch; print(f'      PyTorch: {torch.__version__}'); print(f'      CUDA available: {torch.cuda.is_available()}'); print(f'      GPU: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else \"NONE \u2014 check driver!\"}')"
if ($LASTEXITCODE -ne 0) {
    Write-Host "      WARNING: Could not verify PyTorch install." -ForegroundColor Yellow
}

# --- Step 6: Create Start Menu shortcuts ---
Write-Host ""
Write-Host "[6/7] Creating Start Menu shortcuts..." -ForegroundColor Yellow
try {
    $startMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Daydream"
    New-Item -ItemType Directory -Force -Path $startMenu | Out-Null
    $WshShell = New-Object -ComObject WScript.Shell
    $powershellExe = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"

    # Daydream Server
    $sc = $WshShell.CreateShortcut((Join-Path $startMenu "Daydream Server.lnk"))
    $sc.TargetPath = $powershellExe
    $sc.Arguments  = "-NoProfile -ExecutionPolicy Bypass -File `"$REPO_DIR\start_server.ps1`""
    $sc.WorkingDirectory = $REPO_DIR
    $sc.IconLocation = "$powershellExe,0"
    $sc.Description  = "Launch the Daydream AI bridge server"
    $sc.Save()

    # Update Daydream
    $updCmd = "cd '$REPO_DIR'; git pull; & '.\install_plugin.ps1'; Write-Host ''; Read-Host 'Press Enter to close'"
    $sc = $WshShell.CreateShortcut((Join-Path $startMenu "Update Daydream.lnk"))
    $sc.TargetPath = $powershellExe
    $sc.Arguments  = "-NoProfile -ExecutionPolicy Bypass -Command `"$updCmd`""
    $sc.WorkingDirectory = $REPO_DIR
    $sc.IconLocation = "$powershellExe,0"
    $sc.Description  = "Pull the latest Daydream and redeploy the plugin"
    $sc.Save()

    # Download / re-download Daydream model weights
    $dlCmd = "cd '$REPO_DIR'; & '$PYTHON' prefetch_models.py; Write-Host ''; Read-Host 'Press Enter to close'"
    $sc = $WshShell.CreateShortcut((Join-Path $startMenu "Download Models.lnk"))
    $sc.TargetPath = $powershellExe
    $sc.Arguments  = "-NoProfile -ExecutionPolicy Bypass -Command `"$dlCmd`""
    $sc.WorkingDirectory = $REPO_DIR
    $sc.IconLocation = "$powershellExe,0"
    $sc.Description  = "Prefetch (or re-fetch) Daydream model weights"
    $sc.Save()

    # Daydream Folder (opens install dir in Explorer)
    $sc = $WshShell.CreateShortcut((Join-Path $startMenu "Daydream Folder.lnk"))
    $sc.TargetPath = $REPO_DIR
    $sc.Description = "Open the Daydream install folder"
    $sc.Save()

    Write-Host "      Shortcuts created: $startMenu" -ForegroundColor Green
} catch {
    Write-Host "      WARNING: Could not create Start Menu shortcuts: $_" -ForegroundColor Yellow
    Write-Host "      You can still run .\start_server.ps1 manually from the install folder." -ForegroundColor Yellow
}

# --- Step 7: Prefetch model weights ---
Write-Host ""
Write-Host "[7/7] Downloading model weights..." -ForegroundColor Yellow
if ($SkipPrefetch) {
    Write-Host "      Skipped (-SkipPrefetch). Models will download on first render instead." -ForegroundColor DarkYellow
    Write-Host "      To download them later: Start Menu -> Daydream -> Download Models" -ForegroundColor DarkYellow
} else {
    Write-Host "      This downloads ~13 GB of model weights so the first render is fast." -ForegroundColor DarkYellow
    Write-Host "      Go get coffee -- this can take 10-30 minutes depending on your connection." -ForegroundColor DarkYellow
    Write-Host "      (Re-run anytime: Start Menu -> Daydream -> Download Models)" -ForegroundColor DarkGray
    Write-Host ""
    $prefetch = "$REPO_DIR\prefetch_models.py"
    if (Test-Path $prefetch) {
        & $PYTHON $prefetch
        if ($LASTEXITCODE -ne 0) {
            Write-Host ""
            Write-Host "      WARNING: Some model downloads failed. Re-run later:" -ForegroundColor Yellow
            Write-Host "        Start Menu -> Daydream -> Download Models" -ForegroundColor Yellow
            Write-Host "      (First render will still work -- missing files just download on demand.)" -ForegroundColor Yellow
        }
    } else {
        Write-Host "      WARNING: prefetch_models.py not found at $prefetch" -ForegroundColor Yellow
        Write-Host "      Skipping prefetch. Models will download on first render." -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "==========================================" -ForegroundColor Green
Write-Host "  Setup Complete!" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:"
Write-Host "  1. Start Menu -> Daydream -> Daydream Server" -ForegroundColor Cyan
Write-Host "     (or run .\start_server.ps1 from this folder)"
Write-Host "  2. Open Cinema 4D 2025"
Write-Host "  3. Go to Extensions > Daydream"
Write-Host "  4. Hit Render"
Write-Host ""
Write-Host "NOTE: The other 4 HuggingFace models (RealVisXL, DreamShaper, ZavyChroma," -ForegroundColor DarkYellow
Write-Host "      NightVision) are NOT prefetched -- they download on first selection" -ForegroundColor DarkYellow
Write-Host "      (~6.5 GB each). RealArchvis XL requires a manual CivitAI download," -ForegroundColor DarkYellow
Write-Host "      see INSTALL.md step 6." -ForegroundColor DarkYellow
Write-Host ""
