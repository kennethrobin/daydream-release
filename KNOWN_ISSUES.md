# Daydream — Known Issues & Limitations

Current quirks, bugs, and things on the roadmap. Updated as of the v0.1.1-beta release.

## Platform

- **Windows only.** The Mac branch exists (`main`) but isn't part of this beta. Needs separate install instructions.
- **NVIDIA only.** CUDA required. AMD GPUs won't work. Apple Silicon (Mac) uses MPS on the `main` branch.
- **Cinema 4D 2025 only.** C4D 2024 and 2026 are untested. Plugin may load but UI behavior and preferences path differ.

## Hardware

- **8 GB VRAM is the minimum** and will be tight — expect OOM errors under load. 12+ GB recommended. 24 GB (RTX 3090 / 4090) handles everything comfortably.
- **First model load is slow** — ~60s even with the model cached. Subsequent renders with the same model are ~50s.
- **Model swap takes 30-60s.** Moving between different models unloads/reloads the base model in VRAM.
- **First-time use of any model downloads ~6.5 GB** from HuggingFace. All 6 models = ~40 GB total. Keep an eye on disk space.

## RealArchvis XL

- **Requires manual download.** This model is CivitAI-only (not on HuggingFace in diffusers format). Download the `.safetensors`, rename it, and drop it in `models/` — see [INSTALL.md Step 6](INSTALL.md#step-6-optional-download-realarchvis-xl).
- If you select RealArchvis XL without downloading it, you'll see: `ERROR: Model swap failed: Model file not found`. Falls back to the previous model automatically.

## Plugin UI

- **Docking width works but has quirks.** The docking minimum width floor is fixed, but if you dock the panel very narrow (<250px), the sliders may look cramped. Controls scroll horizontally if needed.
- **Sliders don't work perfectly in docked mode.** If you find the slider drag is finicky, type the value directly — typing always works.
- **Splitter handle between preview and controls** — drag the dotted bar to resize the preview vertically. Note: resizing the preview pushes controls into a scroll area if they don't fit.
- **Scroll wheel zoom in preview doesn't work.** Cinema 4D 2025 doesn't forward mouse scroll wheel events to Python plugins. Use the Zoom spinner (top-right of preview) instead. Double-click the image to reset zoom.
- **HiDPI displays** — tested on 1x and 1.25x scaling. Higher DPI scaling may cause minor layout issues.

## Rendering

- **CFG Scale can occasionally have no visible effect** — sometimes after a model swap or if the server got into a bad state. Restart the server if you see this.
- **Depth slider default is 0.15 (subtle).** Set it higher (0.5-0.8) for stricter spatial adherence. Set it to 0 for pure canny-only (shape-driven).
- **Geo Strength works best at 0.5-0.9.** At 0.0, the AI ignores your geometry almost entirely. At 1.0, every edge is rigidly followed (can look too constrained).
- **Seed 0 = random.** Any positive number = reproducible. Same seed + same settings + same scene = same output.
- **Stop button doesn't actually abort an in-progress render.** It marks the flag, but CUDA inference can't be cleanly interrupted mid-step. The current render will complete, then stop.

## Performance

- **Single GPU only in v0.1.1-beta.** Earlier versions split a preview pass across two GPUs; that path was removed when we dropped the preview anchoring. Multi-GPU re-introduction is tracked for a future version.
- **Upscaling to 4x takes ~5-10s.** Turn it off with the Upscale 4x checkbox if you don't need it.

## Plugin ID Not Yet Registered

The plugin uses ID `1060858`, which is **not yet registered** with Maxon's PluginCafe. In theory, another Cinema 4D plugin using the same ID would collide with Daydream — only one would load. In practice, the odds are very low for a random 7-digit ID.

This will be resolved before the v1.0 public release by registering a guaranteed-unique ID via https://plugincafe.maxon.net.

If you experience the plugin silently failing to load and you have many other C4D plugins installed, this is a possible (though unlikely) cause.

## Not Yet Implemented

These are planned for post-beta:

- **FLUX support** — higher quality model, but ecosystem (ControlNets, LoRAs) not mature enough yet. Tracked in our roadmap.
- **Batch rendering** — queue up multiple prompts/seeds and render them while you're away.
- **Animation support** — render an entire timeline as a sequence.
- **Auto render on viewport change** — like a true interactive preview (IPR). Requires more socket protocol work.
- **More ControlNet types** — OpenPose, Normal Maps, Scribble. Only Canny + ZoeDepth are active.
- **Model presets** — save your favorite model + style + prompt combos.
- **Cloud render option** — for users without a local GPU.

## Security Notes

- The bridge server listens on `localhost:6789`. It's not exposed to your network.
- Only `.safetensors` LoRAs are accepted. `.ckpt` files are rejected because they can contain malicious pickle code.
- AI model weights are downloaded from HuggingFace over HTTPS. No other external network access happens during rendering.

## Reporting Bugs

Please file an issue on GitHub with:

1. **Your GPU model and VRAM** (e.g. "RTX 3060 12GB")
2. **Cinema 4D version** (exact build number from Help > About)
3. **Windows version** (10 or 11)
4. **What you were trying to do** (which model, which preset, what was in your scene)
5. **Error message from the server window** (copy-paste, don't screenshot)
6. **Screenshot of the result** (if it rendered something unexpected)
7. **Steps to reproduce** (if you can figure out a pattern)

The more detail, the faster it gets fixed.
