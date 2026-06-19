#!/usr/bin/env python3
"""
Daydream -- Prefetch Model Weights
===================================
Downloads all the model weights Daydream needs so the first render is fast
instead of waiting 2-5 minutes for HuggingFace/GitHub to stream them in.

Downloads:
  1. Real-ESRGAN 4x upscaler weights (~70 MB, direct from GitHub)
  2. Juggernaut XL v9 (default SDXL model, fp16 variant, ~6.5 GB)
  3. ControlNet Canny SDXL (~2.5 GB)
  4. ControlNet Depth/ZoeDepth SDXL (~2.5 GB)
  5. VAE fp16-fix (~330 MB)
  6. ZoeDepth depth estimator (~1.4 GB, via torch.hub)
  7. Nine style LoRAs (~285 MB, from Daydream's GitHub release)

Total: ~13 GB. HuggingFace files cache to ~/.cache/huggingface/hub/,
torch.hub files to ~/.cache/torch/hub/, style LoRAs land in ./loras/.
Re-running is a no-op once everything's present.

Usage:
  .venv\\Scripts\\python.exe prefetch_models.py
  .venv\\Scripts\\python.exe prefetch_models.py --skip-esrgan
  .venv\\Scripts\\python.exe prefetch_models.py --skip-models
  .venv\\Scripts\\python.exe prefetch_models.py --skip-loras

RealArchvis XL is NOT prefetched because it's CivitAI-only and requires
a manual download (see INSTALL.md). The other 4 optional HuggingFace
models (RealVisXL, DreamShaper, ZavyChroma, NightVision, SDXL Base)
are not prefetched either -- they're downloaded on-demand when you
first select them in the plugin.
"""

from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Real-ESRGAN weights -- direct GitHub release download
ESRGAN_URL  = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth"
ESRGAN_DEST = BASE_DIR / "RealESRGAN_x4plus.pth"

# HuggingFace repos to prefetch.  Keep in sync with MODEL_ID / CONTROLNET_*_ID /
# VAE_ID / LIGHTNING_LORA_REPO constants in phase3_c4d_bridge_v6.py.
HF_REPOS = [
    ("RunDiffusion/Juggernaut-XL-v9",          "Juggernaut XL v9 (default model)"),
    ("diffusers/controlnet-canny-sdxl-1.0",    "ControlNet Canny (SDXL)"),
    ("diffusers/controlnet-zoe-depth-sdxl-1.0","ControlNet Depth / ZoeDepth (SDXL)"),
    ("madebyollin/sdxl-vae-fp16-fix",          "VAE (fp16 fix)"),
]

# (SDXL-Lightning LoRA was used in the v0.1.0-beta two-stage progressive
#  renderer. v0.1.1-beta renders single-pass, so we no longer prefetch it.)

# Style LoRAs -- hosted as GitHub release assets on Mina-Systems/daydream.
# These populate the plugin's LoRA dropdown.  Each file lands in ./loras/
# next to this script.  Users can still drop additional .safetensors files
# into loras/ themselves; the prefetch never overwrites existing files.
LORAS_DIR = BASE_DIR / "loras"
LORAS_RELEASE_BASE = "https://github.com/Mina-Systems/daydream/releases/download/loras-v1"
LORAS = [
    "add-detail-xl.safetensors",
    "aesthetic.safetensors",
    "cinematic-lighting.safetensors",
    "extremely-detailed.safetensors",
    "great-lighting.safetensors",
    "moody-ambiance.safetensors",
    "product-photo.safetensors",
    "sharp-focus.safetensors",
    "studio-lighting.safetensors",
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def format_size(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def download_file(url: str, dest: Path, label: str) -> bool:
    """Direct HTTP download to a local file with a simple percent indicator."""
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  [skip] {label} already exists at {dest}")
        return True

    print(f"  Downloading {label}")
    print(f"    URL:  {url}")
    print(f"    Dest: {dest}")

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")

    def _report(block_num: int, block_size: int, total_size: int) -> None:
        downloaded = block_num * block_size
        if total_size > 0:
            pct = min(100.0, 100.0 * downloaded / total_size)
            print(
                f"\r    {pct:5.1f}%  {format_size(downloaded)} / {format_size(total_size)}",
                end="", flush=True,
            )
        else:
            print(f"\r    {format_size(downloaded)}", end="", flush=True)

    try:
        urllib.request.urlretrieve(url, tmp, _report)
        tmp.replace(dest)
        print()
        print(f"    OK.")
        return True
    except Exception as e:
        print()
        print(f"    FAILED: {e}")
        if tmp.exists():
            tmp.unlink()
        return False


def prefetch_hf_repo(repo_id: str, label: str) -> bool:
    """Prefer the fp16 variant if the repo has one; fall back to full weights."""
    try:
        from huggingface_hub import HfApi, snapshot_download
    except ImportError:
        print(f"    FAILED: huggingface_hub not installed. Run setup_windows.ps1 first.")
        return False

    try:
        api = HfApi()
        files = api.list_repo_files(repo_id)
    except Exception as e:
        print(f"    Could not list repo files ({e}). Downloading default variant.")
        files = []

    has_fp16 = any(".fp16.safetensors" in f for f in files)

    if has_fp16:
        allow = ["*.json", "*.txt", "*.model", "*.fp16.safetensors",
                 "**/*.json", "**/*.txt", "**/*.model", "**/*.fp16.safetensors"]
        variant = "fp16"
    else:
        allow = ["*.json", "*.txt", "*.model", "*.safetensors",
                 "**/*.json", "**/*.txt", "**/*.model", "**/*.safetensors"]
        variant = "full"

    print(f"  {label}")
    print(f"    Repo: {repo_id}  ({variant} variant)")

    try:
        path = snapshot_download(repo_id=repo_id, allow_patterns=allow)
        print(f"    OK: {path}")
        return True
    except Exception as e:
        print(f"    FAILED: {e}")
        return False


def prefetch_hf_file(repo_id: str, filename: str, label: str) -> bool:
    try:
        from huggingface_hub import hf_hub_download
    except ImportError:
        print(f"    FAILED: huggingface_hub not installed.")
        return False

    print(f"  {label}")
    print(f"    Repo: {repo_id} / {filename}")
    try:
        path = hf_hub_download(repo_id=repo_id, filename=filename)
        print(f"    OK: {path}")
        return True
    except Exception as e:
        print(f"    FAILED: {e}")
        return False


def prefetch_zoedepth() -> bool:
    """ZoeDepth is distributed via torch.hub; loading once downloads weights."""
    print("  ZoeDepth depth estimator")
    try:
        import torch
    except ImportError:
        print("    FAILED: torch not installed.")
        return False

    # Mirror bridge server's lenient state_dict loading to handle checkpoint
    # schema drift between ZoeDepth versions.
    _orig = torch.nn.Module.load_state_dict
    def _lenient(self, state_dict, strict=True, **kw):
        return _orig(self, state_dict, strict=False, **kw)
    torch.nn.Module.load_state_dict = _lenient
    try:
        try:
            model = torch.hub.load(
                "isl-org/ZoeDepth", "ZoeD_NK",
                pretrained=True, trust_repo=True,
            )
            del model
            print("    OK.")
            return True
        except Exception as e:
            print(f"    FAILED: {e}")
            print("    (ZoeDepth will try to download again on first server start.)")
            return False
    finally:
        torch.nn.Module.load_state_dict = _orig


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Prefetch Daydream model weights so the first render is fast."
    )
    parser.add_argument("--skip-esrgan", action="store_true",
                        help="Skip Real-ESRGAN weights download.")
    parser.add_argument("--skip-models", action="store_true",
                        help="Skip HuggingFace + torch.hub model downloads.")
    parser.add_argument("--skip-loras", action="store_true",
                        help="Skip style LoRA downloads.")
    args = parser.parse_args()

    print()
    print("=" * 60)
    print("  Daydream -- Prefetch Model Weights")
    print("=" * 60)
    print()
    print(f"Target directory (Real-ESRGAN + LoRAs): {BASE_DIR}")
    print( "HuggingFace cache: ~/.cache/huggingface/hub/")
    print( "torch.hub cache:   ~/.cache/torch/hub/")
    print()

    # Count total steps up-front
    steps = []
    if not args.skip_esrgan:
        steps.append("esrgan")
    if not args.skip_models:
        for repo_id, label in HF_REPOS:
            steps.append(("repo", repo_id, label))
        steps.append(("zoe",))
    if not args.skip_loras:
        steps.append("loras")

    total = len(steps)
    if total == 0:
        print("Nothing to do (everything skipped).")
        return 0

    results = []
    step_num = 0

    if not args.skip_esrgan:
        step_num += 1
        print(f"[{step_num}/{total}] Real-ESRGAN 4x upscaler weights")
        ok = download_file(ESRGAN_URL, ESRGAN_DEST, "Real-ESRGAN weights")
        results.append(("Real-ESRGAN weights", ok))
        print()

    if not args.skip_models:
        for repo_id, label in HF_REPOS:
            step_num += 1
            print(f"[{step_num}/{total}] {label}")
            ok = prefetch_hf_repo(repo_id, label)
            results.append((label, ok))
            print()

        step_num += 1
        print(f"[{step_num}/{total}] ZoeDepth depth estimator")
        ok = prefetch_zoedepth()
        results.append(("ZoeDepth", ok))
        print()

    if not args.skip_loras:
        step_num += 1
        print(f"[{step_num}/{total}] Style LoRAs (~285 MB, {len(LORAS)} files)")
        LORAS_DIR.mkdir(parents=True, exist_ok=True)
        lora_results = []
        for i, name in enumerate(LORAS, 1):
            url  = f"{LORAS_RELEASE_BASE}/{name}"
            dest = LORAS_DIR / name
            print(f"  ({i}/{len(LORAS)}) {name}")
            ok = download_file(url, dest, name)
            lora_results.append(ok)
        all_ok = all(lora_results)
        some_ok = any(lora_results)
        if all_ok:
            results.append((f"Style LoRAs ({len(LORAS)} files)", True))
        elif some_ok:
            n_ok = sum(1 for x in lora_results if x)
            results.append((f"Style LoRAs ({n_ok}/{len(LORAS)} files)", False))
        else:
            results.append(("Style LoRAs", False))
        print()

    # Summary
    print("=" * 60)
    print("  Summary")
    print("=" * 60)
    any_failed = False
    for label, ok in results:
        status = "OK " if ok else "FAIL"
        print(f"  [{status}] {label}")
        if not ok:
            any_failed = True
    print()

    if any_failed:
        print("Some items failed. Check your internet connection and re-run:")
        print("  .venv\\Scripts\\python.exe prefetch_models.py")
        print()
        print("(Anything that failed will be downloaded on-demand at first use,")
        print(" so this is not fatal -- just slower on the first render.)")
        return 1

    print("Prefetch complete. First render should be fast!")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
