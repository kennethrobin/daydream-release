# Daydream v0.1.1-beta

Second public beta of Daydream (by Mina Systems). This release **replaces v0.1.0-beta**. Windows + NVIDIA GPU only.

The headline change: we ripped out the two-stage "preview then refine" pipeline. Renders are now a single full-quality pass. Lighting, materials, and detail all get the full denoising budget instead of inheriting a 4-step Lightning preview. Results look noticeably better, especially for architecture and product-style scenes.

## What changed since v0.1.0-beta

### Render pipeline
- **Single-pass rendering.** ~50s full 1024px SDXL render with DPM++ 2M Karras, proper CFG, and dual ControlNet guidance for the entire run.
- **No more blurry first pass.** v0.1.0-beta ran a 4-step Lightning preview at 512px and then used it as the img2img starting image. That anchored the final image to whatever the rough preview produced, which hurt lighting and material quality. Gone.
- **Live step-by-step preview is still here** — you watch the image sharpen in the plugin window as it generates, same as before.

### Plugin UI
- **Refine Strength slider removed.** It only applied to the img2img stage that no longer exists.
- **CN End slider default raised to 1.00** (full ControlNet guidance throughout). The old 0.70 default was tuned for the two-stage flow.
- Single progress bar color, `Step X/Y` labels.

### Install flow
- Installer no longer prefetches SDXL-Lightning LoRA (unused). Saves ~400 MB.
- Prefetch total is now ~13 GB (down from ~13.5 GB).
- Everything else in the installer is identical: `iwr | iex` one-liner, `.bat` double-click, Start Menu shortcuts, 9 bundled style LoRAs, etc.

### Unchanged (all the good stuff from v0.1.0-beta)
- 6-model switcher (Juggernaut XL v9, RealVisXL V5, DreamShaper XL, ZavyChromaXL, NightVisionXL, RealArchvis XL)
- Dual ControlNet (Canny + ZoeDepth)
- 17 material presets
- 9 bundled style LoRAs + user-droppable `.safetensors` support
- Real-ESRGAN 4x upscale
- Draggable splitter, zoom/pan preview, all the docking-friendly UI bits

## Install

Paste into PowerShell:

```powershell
iwr -useb https://raw.githubusercontent.com/kennethrobin/daydream-release/main/install.ps1 | iex
```

Or download [install-daydream.bat](https://github.com/kennethrobin/daydream-release/raw/main/install-daydream.bat) and double-click.

Either option runs the full install: prereq check, repo clone, Python deps, plugin deploy, Start Menu shortcuts, and ~13 GB of model prefetch so your first render is fast. Budget 15-45 minutes.

Full walkthrough in [INSTALL.md](../INSTALL.md).

## Upgrading from v0.1.0-beta

If you already installed v0.1.0-beta:

1. Open **Start Menu → Daydream → Update Daydream** (or run `git pull` + `.\install_plugin.ps1` in the install folder).
2. Close the old bridge server window if it's running.
3. Fully quit and relaunch Cinema 4D so it picks up the new plugin.
4. Start Menu → Daydream → Daydream Server.
5. Render.

You don't need to re-run the prefetch — all the models you already have are still used. The only thing you no longer need is the SDXL-Lightning LoRA file; it sits idle in the HuggingFace cache and can be deleted if you want (~400 MB):

```powershell
Remove-Item "$env:USERPROFILE\.cache\huggingface\hub\models--ByteDance--SDXL-Lightning" -Recurse -Force
```

## Requirements

- Windows 10 or 11
- NVIDIA GPU with 8 GB+ VRAM (12 GB+ recommended)
- NVIDIA driver 550+
- Python 3.10+
- Cinema 4D 2025
- ~50 GB free disk space

## Known Issues

- RealArchvis XL still requires a manual CivitAI download (no diffusers-format mirror)
- Dual-GPU acceleration temporarily unavailable (will return in a future release — see KNOWN_ISSUES.md)
- 8 GB VRAM cards may OOM at larger resolutions
- C4D 2024/2026 untested
- Scroll wheel zoom in preview doesn't work (C4D 2025 Python API limitation)

Full list in [KNOWN_ISSUES.md](../KNOWN_ISSUES.md).

## Feedback

Please file GitHub issues with:
1. GPU model + VRAM
2. C4D version
3. What you were trying to do (model, preset, scene contents)
4. Error message from the server window (copy-paste, not screenshot)
5. Screenshot of the result (if unexpected)

## Roadmap

- Re-introduce dual-GPU support (independent of any preview stage)
- FLUX model support (pending ControlNet ecosystem maturity)
- Batch rendering, animation sequences
- Auto-render on viewport change (true IPR)
- More ControlNet types (OpenPose, Normal Maps)

---

Built by Kenneth Robin.
