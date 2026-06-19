# Daydream — Installation Guide

Step-by-step install for Windows + NVIDIA GPU.

## Quick Install (Recommended)

Pick one of these two and skip straight to [First Render](#step-5-first-render) afterwards.

### Option A: One PowerShell command

Open PowerShell and paste:

```powershell path=null start=null
iwr -useb https://raw.githubusercontent.com/kennethrobin/daydream-release/main/install.ps1 | iex
```

### Option B: Double-click a file

Download [**install-daydream.bat**](https://github.com/kennethrobin/daydream-release/raw/main/install-daydream.bat) and double-click it. It will open a window and run the same installer behind the scenes.

### What the installer does

1. Checks for Python 3.10+, Git, and an NVIDIA driver. Missing Python / Git can be installed via `winget`; the NVIDIA driver has to be installed manually.
2. Clones `kennethrobin/daydream-release` to `%USERPROFILE%\daydream` (override with `$env:DAYDREAM_INSTALL_DIR` if you want a custom location).
3. Installs Python dependencies into a local `.venv\` (~3 GB download).
4. Deploys the plugin to your Cinema 4D preferences folder.
5. Creates Start Menu shortcuts: **Daydream Server**, **Update Daydream**, **Download Models**, **Daydream Folder**.
6. Pre-downloads ~13 GB of AI weights (Juggernaut XL v9, ControlNets, VAE, ZoeDepth, Real-ESRGAN, and 9 style LoRAs) so your **first render is fast** and the LoRA dropdown is populated out of the box.

Budget 15-45 minutes for a first-time install (dependencies + model prefetch). Re-runs are quick.

After install, launch **Start Menu → Daydream → Daydream Server** and open **Cinema 4D → Extensions → Daydream**.

If a model download fails or you skip the prefetch, you can re-run it anytime via **Start Menu → Daydream → Download Models**.

Prefer to do it by hand? Keep reading — the manual install is below.

---

## Manual Install

### Prerequisites Checklist

Before running the setup script, make sure you have:

- [ ] **Windows 10 or 11**
- [ ] **NVIDIA GPU** with at least 8GB VRAM (check: Task Manager → Performance → GPU)
- [ ] **NVIDIA driver 550+** ([download](https://www.nvidia.com/Download/index.aspx))
- [ ] **Python 3.10 or newer** ([download](https://www.python.org/downloads/))
  - During install, check "Add Python to PATH"
  - Verify in PowerShell: `py --version`
- [ ] **Git** ([download](https://git-scm.com/download/win))
- [ ] **Cinema 4D 2025** installed and launched at least once (this creates your preferences folder)
- [ ] **~50 GB free disk space** (for AI model downloads)

## Step 1: Clone the Repository

Open PowerShell and run:

```powershell path=null start=null
cd $env:USERPROFILE
git clone https://github.com/kennethrobin/daydream-release.git
cd daydream-release
```

This clones the repo to `C:\Users\<you>\daydream-release\`.

## Step 2: Run the Setup Script

```powershell path=null start=null
.\setup_windows.ps1
```

If PowerShell blocks the script, run this first:

```powershell path=null start=null
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

The setup script will:
1. Create a Python virtual environment in `.venv\`
2. Install PyTorch with CUDA 12.6 (~2.5 GB download)
3. Install the rest of the dependencies (diffusers, transformers, Real-ESRGAN, etc.)
4. Auto-detect your Cinema 4D preferences folder and copy the plugin there
5. Verify that CUDA is working
6. Create Start Menu shortcuts
7. Pre-download ~13 GB of model weights (so your first render is fast)

**This takes 15-45 minutes depending on your internet speed** (most of that is the model prefetch). Add `-SkipPrefetch` if you'd rather skip step 7 and let models download on-demand later:

```powershell path=null start=null
.\setup_windows.ps1 -SkipPrefetch
```

You can run the prefetch anytime afterwards via **Start Menu → Daydream → Download Models** (or `.\.venv\Scripts\python.exe prefetch_models.py` in the install dir).

## Step 3: Start the Bridge Server

Easiest way: **Start Menu → Daydream → Daydream Server**.

Or from PowerShell in the install folder:

```powershell path=null start=null
.\start_server.ps1
```

This opens a new PowerShell window running the AI server. Leave it open while you use the plugin (you can minimize it).

The server needs ~30-60 seconds to load models on first launch. Wait until you see:

```
[socket] Listening on localhost:6789
```

## Step 4: Open the Plugin in Cinema 4D

1. Launch Cinema 4D 2025 (if it was already open, restart it)
2. Go to **Extensions > Daydream**
3. The plugin window opens

## Step 5: First Render

1. Open or create a Cinema 4D scene
2. In the Daydream window:
   - **Model**: Leave on Juggernaut XL (default) for your first render
   - **Style**: Pick any preset (try "Brutalist" or "Wabi-Sabi")
   - **Prompt**: Optional — leave empty or add descriptive text
3. Hit **Render**

**If you let the prefetch run in Step 2**, the first render is ~50 seconds — no download wait.

**If you skipped the prefetch**, the first render with a new model takes ~2-3 minutes because the model downloads from HuggingFace (~6.5 GB). After that, switching to an already-downloaded model takes 30-60 seconds, and subsequent renders with the same model are ~50 seconds.

## Step 6 (Optional): Download RealArchvis XL

The 6th model (architecture specialist) requires manual download because it's CivitAI-only:

1. Go to https://civitai.com/models/533040
2. Download the **XL v5.0** `.safetensors` file (you'll need a free CivitAI account)
3. Rename it to `realarchvis-xl.safetensors`
4. Place it in `daydream\models\`

No server restart needed — next time you select RealArchvis XL, it'll find the file.

## Step 7 (Optional): Add More LoRAs

The installer already ships 9 style LoRAs into `loras/` so the LoRA dropdown in the plugin is populated out of the box:

- `add-detail-xl` — fine-detail enhancer (strong, ~218 MB)
- `cinematic-lighting` — dramatic lighting
- `sharp-focus` — crisp textures
- `moody-ambiance` — atmospheric mood
- `great-lighting`, `studio-lighting`, `product-photo`, `extremely-detailed`, `aesthetic`

Want more? LoRAs are small style-adapter files that bias the rendered image toward a specific aesthetic. Drop your own in:

1. Browse [CivitAI](https://civitai.com) or [HuggingFace](https://huggingface.co) for SDXL LoRAs.
2. Download `.safetensors` files only (other formats are rejected).
3. Drop them into `daydream\loras\`.
4. They appear in the LoRA dropdown inside the plugin on next render.

---

## Troubleshooting

### "Python is not recognized" / `py` not found

Install Python from [python.org](https://www.python.org/downloads/). Check "Add Python to PATH" during install. Restart PowerShell.

### PowerShell blocks the script

```powershell path=null start=null
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

### "Could not find C4D preferences folder"

You need to launch Cinema 4D at least once so it creates its preferences. Then re-run the setup script. Or manually copy the plugin:

```powershell path=null start=null
# Find your actual C4D prefs folder
Get-ChildItem "$env:APPDATA\Maxon" -Directory

# Copy the plugin (replace <YOUR_SUFFIX> with what you see)
Copy-Item "plugin\daydream\daydream.pyp" "$env:APPDATA\Maxon\Maxon Cinema 4D 2025_<YOUR_SUFFIX>\plugins\daydream\daydream.pyp" -Force
```

### "CUDA not available" after install

- Check NVIDIA driver is 550+: `nvidia-smi` in PowerShell
- Verify PyTorch sees your GPU: `.venv\Scripts\python.exe -c "import torch; print(torch.cuda.is_available())"` should print `True`
- If it prints `False`, your CUDA driver may be too old — update from nvidia.com

### Plugin doesn't appear in Extensions menu

- Make sure you **fully quit and relaunch** Cinema 4D (not just close the window)
- Check C4D console (Extensions > Console): if there's a Python error loading the plugin, the path or deployment failed
- Re-run `install_plugin.ps1` to redeploy

### Server crashes with "CUDA out of memory"

- Your GPU has less than 8 GB VRAM, or something else is using VRAM
- Close other GPU-intensive apps (games, Chrome, video editors)
- Try a lower resolution (512 or 768 instead of 1024)
- Try a different model — some are slightly smaller

### "Bridge server not running" error in plugin

- Make sure the server window from Step 3 is still open
- Look for `[socket] Listening on localhost:6789` in the server window
- If the server crashed, close the window and re-run `start_server.ps1`

### Renders look like muddy grey garbage

- Make sure **Geo Strength** is at 0.85 (default) and not 0
- Make sure **CFG Scale** is at 9.0 (default) and not something extreme
- Try a different **Style** preset
- Try a different **Model**
- If the issue persists, check the server window for errors — sometimes a model is corrupted and needs a re-download (delete `~/.cache/huggingface/hub/models--<name>` and retry)

### The first render takes forever

Yes. The first time you use any model, it downloads ~6.5 GB from HuggingFace. Subsequent uses are fast. The server window shows download progress.

### Models are eating my disk space

Each SDXL model is ~6.5 GB. 6 models = ~40 GB in `~/.cache/huggingface/hub/`. You can delete specific models:

```powershell path=null start=null
Remove-Item "$env:USERPROFILE\.cache\huggingface\hub\models--RunDiffusion--Juggernaut-XL-v9" -Recurse -Force
```

They'll re-download when you select that model again.

---

## Updating Daydream

```powershell path=null start=null
cd daydream-release
git pull
.\install_plugin.ps1  # Re-deploys the plugin to your C4D prefs folder
```

Restart Cinema 4D after a plugin update. No need to restart the server unless `phase3_c4d_bridge_v6.py` changed.

---

## What's Next

Once everything is running, check [KNOWN_ISSUES.md](KNOWN_ISSUES.md) for tips, limitations, and workarounds.

Happy rendering!
