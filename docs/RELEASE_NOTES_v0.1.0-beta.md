# Daydream v0.1.0-beta

First public beta release of Daydream (by Mina Systems). Windows + NVIDIA GPU only.

## What's in the Beta

### AI Render Pipeline
- **6 SDXL models** with hot-swap support — Juggernaut XL, RealVisXL V5, DreamShaper XL, ZavyChromaXL, NightVisionXL, RealArchvis XL
- **Dual ControlNet** — Canny edges + ZoeDepth maps guide generation
- **Progressive rendering** — Lightning preview (~4s) + DPM++ refine (~45s)
- **Real-ESRGAN 4x upscaling** to 4096x4096
- **LoRA support** for style adapters
- **17 material presets** — Brutalist, Wabi-Sabi, Bioluminescent, Solarpunk, and more

### C4D Plugin
- **Single-window UI** — image preview, progress bar, all controls
- **Live progressive preview** — image sharpens in real time during render
- **Draggable splitter** to resize the preview area
- **Zoom/pan/fit/fill** image viewer
- **Docking-friendly layout** — works at any panel width
- **Model switcher** — pick a model, style, prompt, and render

### Documentation
- `README.md` — project overview and quick start
- `INSTALL.md` — detailed install walkthrough with troubleshooting
- `KNOWN_ISSUES.md` — current quirks and limitations
- `LICENSE` — MIT

### Install Scripts
- `setup_windows.ps1` — one-shot install (venv, deps, plugin deploy)
- `start_server.ps1` — launch the AI bridge server
- `install_plugin.ps1` — redeploy the plugin after updates

## Requirements

- Windows 10 or 11
- NVIDIA GPU with 8GB+ VRAM (12GB+ recommended)
- NVIDIA driver 550+
- Python 3.10+
- Cinema 4D 2025
- ~50 GB free disk space

## Installation

```powershell
git clone https://github.com/kennethrobin/daydream-release.git
cd daydream-release
.\setup_windows.ps1
.\start_server.ps1
# Then: Cinema 4D > Extensions > Daydream
```

See [INSTALL.md](INSTALL.md) for the full walkthrough.

## Known Issues

- RealArchvis XL requires manual download from CivitAI
- First render of each model downloads ~6.5 GB from HuggingFace
- 8 GB VRAM cards may OOM under some settings — see KNOWN_ISSUES.md
- C4D 2024/2026 untested (plugin may load but unverified)
- Scroll wheel zoom in preview doesn't work (C4D 2025 Python API limitation)

Full list in [KNOWN_ISSUES.md](KNOWN_ISSUES.md).

## Feedback

Please file GitHub issues with:
1. GPU model + VRAM
2. C4D version
3. What you were doing
4. Error message from the server window
5. Screenshot if applicable

## Roadmap (Post-Beta)

- FLUX model support (once ControlNet ecosystem matures)
- Batch rendering
- Animation/sequence support
- Auto-render on viewport change (true IPR)
- More ControlNet types (OpenPose, Normal Maps)
- Model + style preset combos

---

Built by Kenneth Robin.
