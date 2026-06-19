# Daydream
**AI render engine for Cinema 4D.** Turns your 3D scene into stylized images using open-source diffusion models and ControlNet. Runs entirely on your machine — no cloud APIs, no subscriptions, no data leaves your PC.
By [Mina Systems](https://github.com/Mina-Systems).
> ⚠️ **Beta software.** Windows + NVIDIA GPU only. Expect rough edges.
## What It Does
Your Cinema 4D scene drives the composition. The AI adds materials, lighting, atmosphere, and detail.
Build a scene with grey cubes. Daydream can interpret those cubes as a brutalist concrete building, a glossy bubblegum sculpture, a solarpunk city — whatever you prompt it for. Your geometry stays recognizable; everything else gets reimagined.
## Features
- **6 SDXL models** — Juggernaut XL, RealVisXL V5, DreamShaper XL, ZavyChromaXL, NightVisionXL, RealArchvis XL. Switch between them from the plugin UI.
- **Dual ControlNet** — Canny edges + ZoeDepth maps guide the generation to match your scene
- **17 material presets** — Brutalist, Wabi-Sabi, Bioluminescent, Solarpunk, Art Deco, and more
- **Single-pass high-quality rendering** — ~50s full 1024px SDXL render with live step-by-step preview (no blurry first pass)
- **4x upscaling** — Real-ESRGAN post-process takes 1024px output to 4096px
- **LoRA support** — 9 style LoRAs bundled (cinematic lighting, sharp focus, detail tweakers, etc.); drop more `.safetensors` into `loras/` anytime
- **Live preview window** — Interactive zoom, pan, fit/fill, resizable split with controls
## Requirements
### Hardware
- **GPU**: NVIDIA, 8GB VRAM minimum (RTX 3060 12GB or better recommended)
- **Disk**: ~50GB free (models download on first use; each is ~6.5GB)
- **RAM**: 16GB system RAM recommended
### Software
- **Windows 10 or 11**
- **Cinema 4D 2025** (other versions untested)
- **Python 3.10+** (3.13 recommended, install via [python.org](https://www.python.org/downloads/))
- **NVIDIA driver 550+** (for CUDA 12.6 support)
## Quick Install
**Option A — one PowerShell command** (fastest):
```powershell
iwr -useb https://raw.githubusercontent.com/kennethrobin/daydream-release/main/install.ps1 | iex
```
**Option B — double-click a file** (no PowerShell knowledge needed):
Download [**install-daydream.bat**](https://github.com/kennethrobin/daydream-release/raw/main/install-daydream.bat) and double-click it.
Either option checks for prerequisites (Python, Git, NVIDIA driver), clones the repo to `%USERPROFILE%\daydream`, installs dependencies, deploys the plugin, creates Start Menu shortcuts, and pre-downloads ~13 GB of AI model weights so your **first render is fast** (no waiting for HuggingFace mid-session).
Budget 15-45 minutes for the full install (mostly the model download). Grab a coffee.
After install: **Start Menu → Daydream → Daydream Server**, then open Cinema 4D **→ Extensions → Daydream**.
## Manual Install
If you prefer to install by hand:
```powershell
# 1. Clone the repo
git clone https://github.com/kennethrobin/daydream-release.git
cd daydream-release
# 2. Run the setup script (venv, deps, plugin, shortcuts, ~13 GB model prefetch)
.\setup_windows.ps1
#    (add -SkipPrefetch if you'd rather download models on-demand)
# 3. Start the server (opens in a new window)
.\start_server.ps1
# 4. In Cinema 4D: Extensions > Daydream
# Hit Render. With the prefetch done, first render is ~50s like any other.
```
**Full walkthrough:** See [INSTALL.md](INSTALL.md) for detailed instructions and troubleshooting.
## Models Available
| Model | Best For |
|-------|----------|
| Juggernaut XL v9 | Cinematic, versatile workhorse (default) |
| RealVisXL V5 | Hyper-photorealism, DSLR portraits |
| DreamShaper XL | Fantasy, artistic, painterly |
| ZavyChromaXL | Vivid saturated colors, magic-realism |
| NightVisionXL | Dark, moody, dramatic cinema |
| RealArchvis XL | Architecture, interiors (manual download — see INSTALL.md) |
## How It Works
```
Cinema 4D viewport
      │
      ├──► Canny edge detection ──┐
      │                            ├──► SDXL + dual ControlNet
      └──► ZoeDepth map ──────────┘         │
                                            ├──► DPM++ 2M Karras single-pass (~50s, 1024px)
                                            └──► Real-ESRGAN 4x upscale (~8s)
                                                     │
                                              Final 4096x4096 image
```
For a deep dive on the architecture, diffusion, ControlNet, and the ecosystem, see the internal technical guide (not public).
## Known Issues
See [KNOWN_ISSUES.md](KNOWN_ISSUES.md) for current limitations and workarounds.
## Documentation
- **[INSTALL.md](INSTALL.md)** — Step-by-step install guide + troubleshooting
- **[KNOWN_ISSUES.md](KNOWN_ISSUES.md)** — Current quirks and limitations
## License
Daydream source code: [MIT License](LICENSE)
AI model weights downloaded at runtime are subject to their own licenses (mostly CreativeML Open RAIL++ M). See the LICENSE file for details.
## Feedback
This is beta software. Expect bugs. Please file issues on GitHub with:
- Your GPU model and VRAM
- C4D version
- What you were trying to do
- Error message from the server window (if any)
- Screenshot of the result (if it rendered something unexpected)
