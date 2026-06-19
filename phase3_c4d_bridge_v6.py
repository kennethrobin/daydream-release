"""
Daydream — C4D Bridge Server  (v6 — Juggernaut XL + img2img ControlNet)
========================================================================
By Mina Systems.
Architecture:
  Juggernaut XL v9 (photorealistic SDXL fine-tune)
  + ControlNet ZoeDepth SDXL (geometry preservation)
  + ZoeDepth depth estimator (matched to ControlNet training data)
  + DPM++ 2M Karras scheduler (20 steps, ~50s on M1 Ultra)
  + img2img pipeline (clean progressive rendering from viewport)
  + CFG = 7.5 (prompts and presets drive the output)

Socket protocol:
    Request  (JSON): {"image_path": "/path/to/viewport.png",
                      "preset": "brutalist",   # or "prompt" key
                      "prompt": "...",
                      "negative_prompt": "...",
                      "strength": 0.5,         # AI Influence 0.0-1.0
                      "steps": 20,
                      "seed": 42,
                      "width": 1024,
                      "height": 1024}
    Progress (JSON): {"type": "progress", "step": N, "total": T, "image_path": "..."}
    Response (JSON): {"status": "ok", "output_path": "...", "elapsed": T}
"""

import os
import sys
import json
import time
import socket
import struct
import tempfile
import threading
import subprocess
import argparse
from pathlib import Path

# --- Guard: check environment ---
try:
    import torch
except ImportError:
    print("ERROR: PyTorch not found.")
    print("Run setup_windows.ps1 first, then start_server.ps1.")
    sys.exit(1)

# --- Compatibility fix: timm >=0.9 renamed Block.drop_path ---
try:
    import timm.models.vision_transformer as _vit
    if not hasattr(_vit.Block, 'drop_path'):
        _vit.Block.drop_path = property(
            lambda self: self.drop_path1 if hasattr(self, 'drop_path1') else torch.nn.Identity()
        )
except Exception:
    pass

# Patch timm beit.Block (ZoeDepth BEiT backbone — drop_path renamed to drop_path1/2)
try:
    import timm.models.beit as _beit
    if hasattr(_beit, 'Block') and not hasattr(_beit.Block, 'drop_path'):
        _beit.Block.drop_path = property(
            lambda self: self.drop_path1 if hasattr(self, 'drop_path1') else torch.nn.Identity()
        )
except Exception:
    pass

import numpy as np
import matplotlib
import matplotlib.cm
import cv2
from PIL import Image
from diffusers import (
    StableDiffusionXLControlNetPipeline,
    StableDiffusionXLControlNetImg2ImgPipeline,
    ControlNetModel,
    AutoencoderKL,
    DPMSolverMultistepScheduler,
    EulerDiscreteScheduler,
)
# Real-ESRGAN upscaler (Stage 3)
# Shim for basicsr: torchvision removed functional_tensor in v0.20+
import types as _types
import torchvision.transforms.functional as _tvF
_shim = _types.ModuleType('torchvision.transforms.functional_tensor')
_shim.rgb_to_grayscale = _tvF.rgb_to_grayscale
sys.modules['torchvision.transforms.functional_tensor'] = _shim

try:
    from realesrgan import RealESRGANer
    from basicsr.archs.rrdbnet_arch import RRDBNet
    _HAS_REALESRGAN = True
except ImportError:
    _HAS_REALESRGAN = False


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

MODEL_ID             = "RunDiffusion/Juggernaut-XL-v9"
CONTROLNET_CANNY_ID  = "diffusers/controlnet-canny-sdxl-1.0"
CONTROLNET_DEPTH_ID  = "diffusers/controlnet-zoe-depth-sdxl-1.0"
VAE_ID               = "madebyollin/sdxl-vae-fp16-fix"

PROGRESS_DIR  = Path(tempfile.gettempdir()) / "daydream_progress"

DEFAULT_NEG_PROMPT = (
    "blurry, low quality, deformed, distorted, disfigured, "
    "low resolution, noise, grain, jpeg artifacts, watermark, "
    "text, logo, flat, cartoon, anime, painting, illustration, "
    "overexposed, underexposed, oversaturated, ugly, tiling, "
    "poorly drawn, out of frame, extra limbs, mutation, cropped"
)

BASE_DIR     = Path(__file__).parent
WATCH_DIR    = BASE_DIR / "test_images"
OUTPUT_DIR   = BASE_DIR / "output"
PRESETS_PATH = BASE_DIR / "presets.json"

DEFAULT_HOST  = "localhost"
DEFAULT_PORT  = 6789
POLL_INTERVAL = 1.0

# v2 Progressive render
LIGHTNING_LORA_REPO  = "ByteDance/SDXL-Lightning"
LIGHTNING_LORA_FILE  = "sdxl_lightning_4step_lora.safetensors"
LIGHTNING_STEPS      = 4
PREVIEW_SIZE         = 512
REFINE_STRENGTH      = 0.6    # img2img strength: higher = richer detail, lower = more Stage 1 preserved

# Model allowlist (verified safe for personal + commercial use, all Open RAIL++)
# Values: HuggingFace repo ID for from_pretrained(), OR a local .safetensors
# path (absolute or relative to MODELS_DIR) for from_single_file().
MODEL_ALLOWLIST = {
    "juggernaut-xl-v9":   "RunDiffusion/Juggernaut-XL-v9",
    "realvisxl-v5":       "SG161222/RealVisXL_V5.0",
    "dreamshaper-xl":     "Lykon/dreamshaper-xl-v2-turbo",
    "zavychroma-xl":      "stablediffusionapi/zavy-chroma-xl-la",
    "nightvision-xl":     "stablediffusionapi/nightvisionxl-nightvisionxlv900",
    "realarchvis-xl":     "realarchvis-xl.safetensors",   # local file in MODELS_DIR
    "sdxl-base-1.0":      "stabilityai/stable-diffusion-xl-base-1.0",
}
DEFAULT_MODEL_KEY = "juggernaut-xl-v9"
MODELS_DIR = BASE_DIR / "models"

LORAS_DIR = BASE_DIR / "loras"

# Real-ESRGAN upscaler
ESRGAN_MODEL_PATH = BASE_DIR / "RealESRGAN_x4plus.pth"
ESRGAN_SCALE      = 4   # 1024 → 4096
ESRGAN_BLEND      = 0.85 # 1.0 = full ESRGAN (smooth), 0.0 = Lanczos only (textured)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_presets():
    if PRESETS_PATH.exists():
        with open(PRESETS_PATH) as f:
            return json.load(f)
    return {}


def scan_loras():
    """Return sorted list of .safetensors files in loras/ directory."""
    LORAS_DIR.mkdir(exist_ok=True)
    return sorted(p for p in LORAS_DIR.iterdir() if p.suffix == ".safetensors")


def get_device():
    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    print("WARNING: No GPU found — falling back to CPU (will be slow)")
    return "cpu"


def open_in_preview(path):
    """Open a file in the OS default viewer."""
    try:
        if sys.platform == "win32":
            os.startfile(str(path))
        else:
            subprocess.Popen(["open", str(path)])
    except Exception as e:
        print(f"  Could not open file: {e}")



# ---------------------------------------------------------------------------
# Optional: Metal Flash Attention (MPS only, 2-5x faster attention)
# ---------------------------------------------------------------------------
try:
    import metal_flash_sdpa
    if hasattr(metal_flash_sdpa, 'enable'):
        metal_flash_sdpa.enable()
    elif hasattr(metal_flash_sdpa, 'replace_sdpa'):
        metal_flash_sdpa.replace_sdpa()
    print("[Daydream] Metal Flash Attention enabled")
except ImportError:
    pass
except Exception as e:
    print(f"[Daydream] Metal Flash Attention skipped: {e}")


# ---------------------------------------------------------------------------
# AI Render Server
# ---------------------------------------------------------------------------

class AIRenderServer:
    """
    Daydream v6: Juggernaut XL + ControlNet ZoeDepth + img2img pipeline.
    - ZoeDepth depth maps matched to ControlNet training data
    - DPM++ 2M Karras scheduler (20 steps default)
    - CFG = 7.5 (prompts drive the output)
    - img2img: starts from viewport image (clean progressive rendering)
    - AI Influence controls both strength and controlnet_conditioning_scale
    """

    def __init__(self, force_single_gpu=False, model_key=None):
        self.device       = get_device()
        self.zoe_model    = None
        self.pipe         = None
        self.pipe_img2img = None
        self._loaded      = False
        self._render_lock = threading.Lock()
        self._base_scheduler_config = None

        # Model selection (allowlist)
        model_key = model_key or DEFAULT_MODEL_KEY
        if model_key not in MODEL_ALLOWLIST:
            raise ValueError(
                f"Unknown model '{model_key}'. "
                f"Choose from: {list(MODEL_ALLOWLIST.keys())}"
            )
        self._model_id  = MODEL_ALLOWLIST[model_key]
        self._model_key = model_key

        # User LoRA tracking (loaded on-demand, cached between renders)
        self._current_user_lora = None

        # Dual-GPU auto-detection
        self._dual_gpu  = False
        self._device_s1 = self.device    # Stage 1 (preview)
        self._device_s2 = self.device    # Stage 2 (refine)
        if (self.device == "cuda"
                and torch.cuda.device_count() >= 2
                and not force_single_gpu):
            self._dual_gpu  = True
            self._device_s1 = "cuda:0"
            self._device_s2 = "cuda:1"

    def load(self):
        """Load all models into memory. Call once at startup."""
        print("\n" + "=" * 60)
        print(f"  Daydream \u2014 {self._model_key} + ZoeDepth + Dual ControlNet")
        print("=" * 60)
        print(f"  Device: {self.device}")
        if self._dual_gpu:
            print(f"  Dual-GPU: preview → cuda:0 ({torch.cuda.get_device_name(0)})")
            print(f"            refine  → cuda:1 ({torch.cuda.get_device_name(1)})")
        print()

        t0 = time.time()

        # 1. ZoeDepth (CPU) — use strict=False to handle version mismatches
        print("[1/5] Loading ZoeDepth depth estimator...")
        try:
            # Monkey-patch load_state_dict to ignore extra keys from newer checkpoints
            _orig_load = torch.nn.Module.load_state_dict
            def _lenient_load(self_mod, state_dict, strict=True, **kw):
                return _orig_load(self_mod, state_dict, strict=False, **kw)
            torch.nn.Module.load_state_dict = _lenient_load
            try:
                self.zoe_model = torch.hub.load(
                    "isl-org/ZoeDepth", "ZoeD_NK", pretrained=True
                )
            finally:
                torch.nn.Module.load_state_dict = _orig_load
            self.zoe_model = self.zoe_model.eval()
            print(f"      ZoeDepth ready ({time.time() - t0:.1f}s)")
        except Exception as e:
            print(f"      ZoeDepth failed: {e}")
            print("      Depth ControlNet will be disabled (canny-only mode)")
            self.zoe_model = None

        # 2. ControlNet Canny
        t1 = time.time()
        print("[2/5] Loading ControlNet Canny (SDXL)...")
        controlnet_canny = ControlNetModel.from_pretrained(
            CONTROLNET_CANNY_ID,
            torch_dtype=torch.float16,
        )
        print(f"      Ready ({time.time() - t1:.1f}s)")

        # 3. ControlNet Depth (ZoeDepth)
        t1b = time.time()
        controlnet_depth = None
        if self.zoe_model is not None:
            print("[3/5] Loading ControlNet Depth (SDXL)...")
            controlnet_depth = ControlNetModel.from_pretrained(
                CONTROLNET_DEPTH_ID,
                torch_dtype=torch.float16,
            )
            print(f"      Ready ({time.time() - t1b:.1f}s)")
        else:
            print("[3/5] ControlNet Depth skipped (no ZoeDepth)")

        # Build controlnet list for multi-ControlNet
        if controlnet_depth is not None:
            controlnets = [controlnet_canny, controlnet_depth]
        else:
            controlnets = controlnet_canny  # single ControlNet fallback

        # Store shared components for model swapping
        self._shared_controlnets = controlnets

        # 4. VAE (fp16-fixed)
        t2 = time.time()
        print("[4/5] Loading VAE (fp16-fixed)...")
        vae = AutoencoderKL.from_pretrained(
            VAE_ID,
            torch_dtype=torch.float16,
        )
        self._shared_vae = vae
        print(f"      Ready ({time.time() - t2:.1f}s)")

        # 5. Base model + Multi-ControlNet pipeline
        t3 = time.time()
        print(f"[5/5] Loading {self._model_key} (txt2img + Multi-ControlNet)...")
        try:
            self.pipe = StableDiffusionXLControlNetPipeline.from_pretrained(
                self._model_id,
                controlnet=controlnets,
                vae=vae,
                torch_dtype=torch.float16,
                variant="fp16",
            )
        except Exception as e:
            print(f"      fp16 variant failed ({e}), retrying without variant...")
            self.pipe = StableDiffusionXLControlNetPipeline.from_pretrained(
                self._model_id,
                controlnet=controlnets,
                vae=vae,
                torch_dtype=torch.float16,
            )

        # DPM++ 2M Karras scheduler (fast, high quality)
        self.pipe.scheduler = DPMSolverMultistepScheduler.from_config(
            self.pipe.scheduler.config,
            algorithm_type="dpmsolver++",
            use_karras_sigmas=True,
        )
        self.pipe = self.pipe.to(self._device_s1)
        print(f"      Ready ({time.time() - t3:.1f}s)")

        # Memory optimizations
        self.pipe.vae.enable_slicing()

        # CUDA: enable xformers memory-efficient attention if available
        if self.device == "cuda":
            try:
                self.pipe.enable_xformers_memory_efficient_attention()
                print("  xformers memory efficient attention enabled")
            except Exception:
                pass  # xformers not installed — standard attention used

        # Save base scheduler config for switching between stages
        self._base_scheduler_config = dict(self.pipe.scheduler.config)

        # v7 single-pass: no img2img pipeline, no Lightning LoRA
        self.pipe_img2img     = None
        self._lightning_loaded = False

        # Real-ESRGAN upscaler (loads on cuda:0, lightweight)
        self._upscaler = None
        if _HAS_REALESRGAN and ESRGAN_MODEL_PATH.exists():
            print("[v3] Loading Real-ESRGAN 4x upscaler...")
            t_up = time.time()
            try:
                esrgan_model = RRDBNet(
                    num_in_ch=3, num_out_ch=3, num_feat=64,
                    num_block=23, num_grow_ch=32, scale=4,
                )
                self._upscaler = RealESRGANer(
                    scale=4,
                    model_path=str(ESRGAN_MODEL_PATH),
                    model=esrgan_model,
                    tile=512,       # tile to avoid OOM on large images
                    tile_pad=10,
                    half=True,      # fp16
                    device=self._device_s1,
                )
                print(f"      Real-ESRGAN ready ({time.time() - t_up:.1f}s)")
            except Exception as e:
                print(f"      Real-ESRGAN failed: {e}")
                self._upscaler = None
        else:
            if not _HAS_REALESRGAN:
                print("[v3] Real-ESRGAN not installed (pip install realesrgan basicsr)")
            elif not ESRGAN_MODEL_PATH.exists():
                print(f"[v3] Real-ESRGAN model not found: {ESRGAN_MODEL_PATH}")

        total = time.time() - t0
        self._loaded = True
        print()
        self._multi_cn = controlnet_depth is not None
        print(f"  All models loaded in {total:.1f}s. Server is ready.")
        cn_mode = "Canny + Depth (multi-ControlNet)" if self._multi_cn else "Canny only"
        print(f"  Model: {self._model_key} | ControlNet: {cn_mode} | Device: {self.device}")
        if self._dual_gpu:
            print(f"  GPU Layout: cuda:0 \u2192 render  (cuda:1 unused in single-pass mode)")
        loras = scan_loras()
        if loras:
            print(f"  LoRAs available: {', '.join(p.stem for p in loras)}")
        else:
            print(f"  LoRAs: none (place .safetensors in {LORAS_DIR})")
        print("=" * 60 + "\n")

    # ------------------------------------------------------------------
    # Model hot-swap
    # ------------------------------------------------------------------

    def _resolve_model_path(self, model_key):
        """Resolve a model key to (model_id_or_path, is_local_file)."""
        model_id = MODEL_ALLOWLIST[model_key]
        # Check if it's a local .safetensors file
        if model_id.endswith(".safetensors"):
            p = Path(model_id)
            if not p.is_absolute():
                p = MODELS_DIR / model_id
            return str(p), True
        return model_id, False

    def _load_base_model(self, model_key):
        """Load a base model into txt2img + img2img pipelines.
        Reuses shared ControlNets and VAE.  Returns in ~30-60s."""
        model_id, is_local = self._resolve_model_path(model_key)
        t0 = time.time()
        print(f"\n  Loading model: {model_key} ...")

        # --- txt2img pipeline ---
        if is_local:
            if not Path(model_id).exists():
                raise FileNotFoundError(
                    f"Model file not found: {model_id}\n"
                    f"Download from CivitAI and place in {MODELS_DIR}")
            self.pipe = StableDiffusionXLControlNetPipeline.from_single_file(
                model_id,
                controlnet=self._shared_controlnets,
                vae=self._shared_vae,
                torch_dtype=torch.float16,
            )
        else:
            try:
                self.pipe = StableDiffusionXLControlNetPipeline.from_pretrained(
                    model_id,
                    controlnet=self._shared_controlnets,
                    vae=self._shared_vae,
                    torch_dtype=torch.float16,
                    variant="fp16",
                )
            except Exception:
                self.pipe = StableDiffusionXLControlNetPipeline.from_pretrained(
                    model_id,
                    controlnet=self._shared_controlnets,
                    vae=self._shared_vae,
                    torch_dtype=torch.float16,
                )

        self.pipe.scheduler = DPMSolverMultistepScheduler.from_config(
            self.pipe.scheduler.config,
            algorithm_type="dpmsolver++",
            use_karras_sigmas=True,
        )
        self.pipe = self.pipe.to(self._device_s1)
        self.pipe.vae.enable_slicing()
        if self.device == "cuda":
            try:
                self.pipe.enable_xformers_memory_efficient_attention()
            except Exception:
                pass
        self._base_scheduler_config = dict(self.pipe.scheduler.config)

        # v7 single-pass: no img2img pipeline, no Lightning LoRA
        self.pipe_img2img      = None
        self._lightning_loaded = False

        self._model_key = model_key
        self._model_id  = MODEL_ALLOWLIST[model_key]
        self._current_user_lora = None  # reset LoRA cache on swap
        print(f"  Model {model_key} ready ({time.time() - t0:.1f}s)")

    def swap_model(self, model_key):
        """Hot-swap to a different base model. No-op if already loaded.
        If the new model fails to load, the previous model is restored."""
        if model_key == self._model_key:
            return
        if model_key not in MODEL_ALLOWLIST:
            raise ValueError(f"Unknown model '{model_key}'. "
                             f"Choose from: {list(MODEL_ALLOWLIST.keys())}")

        with self._render_lock:
            previous_key = self._model_key
            print(f"\n{'='*60}")
            print(f"  Swapping model: {previous_key} \u2192 {model_key}")
            print(f"{'='*60}")

            # Free current model VRAM
            del self.pipe
            self.pipe = None
            self.pipe_img2img = None
            if self.device == "cuda":
                torch.cuda.empty_cache()

            try:
                self._load_base_model(model_key)
            except Exception as e:
                print(f"  SWAP FAILED: {e}")
                print(f"  Restoring previous model: {previous_key}")
                try:
                    self._load_base_model(previous_key)
                except Exception as e2:
                    print(f"  CRITICAL: Could not restore {previous_key}: {e2}")
                raise

    def extract_canny(self, image, low=100, high=200):
        """Extract canny edges from a PIL Image. Returns RGB PIL Image."""
        img_array = np.array(image)
        edges = cv2.Canny(img_array, low, high)
        edges_rgb = np.concatenate([edges[:, :, None]] * 3, axis=2)
        return Image.fromarray(edges_rgb)

    def extract_depth(self, image):
        """Extract ZoeDepth map. Returns RGB PIL Image with gray_r colorization."""
        depth = self.zoe_model.infer_pil(image)  # numpy array
        return self._colorize_depth(depth)

    def _truncate_prompt(self, text, max_tokens=75):
        """Truncate prompt to fit within CLIP's 77-token limit (75 content + 2 special).
        Checks BOTH SDXL tokenizers and truncates to the shorter of the two."""
        if not text:
            return text
        try:
            ids1 = self.pipe.tokenizer.encode(text, add_special_tokens=False)
            ids2 = self.pipe.tokenizer_2.encode(text, add_special_tokens=False)
            longest = max(len(ids1), len(ids2))
            if longest <= max_tokens:
                return text
            if len(ids2) >= len(ids1):
                truncated = self.pipe.tokenizer_2.decode(
                    ids2[:max_tokens], clean_up_tokenization_spaces=True)
            else:
                truncated = self.pipe.tokenizer.decode(
                    ids1[:max_tokens], clean_up_tokenization_spaces=True)
            print(f"  [Prompt] Truncated {longest} → {max_tokens} tokens")
            return truncated
        except Exception:
            return text

    # ------------------------------------------------------------------
    # LoRA management (PEFT adapters)
    # ------------------------------------------------------------------

    def _ensure_user_lora(self, lora_path):
        """
        Load a user LoRA as the 'user_style' PEFT adapter on self.pipe.
        Only .safetensors accepted. Cached between renders.
        Returns True if the LoRA is ready.
        """
        if lora_path is None:
            return False

        lora_path = str(lora_path)

        # Already loaded — skip
        if self._current_user_lora == lora_path:
            return True

        # Security: only safetensors (no pickle)
        if not lora_path.endswith(".safetensors"):
            print(f"  LoRA rejected: only .safetensors accepted")
            return False

        if not Path(lora_path).exists():
            print(f"  LoRA not found: {lora_path}")
            return False

        pipe = self.pipe

        # Unload previous user LoRA
        if self._current_user_lora is not None:
            try:
                pipe.delete_adapters(["user_style"])
            except Exception:
                pass

        print(f"  Loading user LoRA: {Path(lora_path).name}")
        t_lora = time.time()
        pipe.load_lora_weights(
            lora_path,
            adapter_name="user_style",
        )
        pipe.disable_lora()  # loaded but inactive until render time
        self._current_user_lora = lora_path
        print(f"  LoRA ready ({time.time() - t_lora:.1f}s)")
        return True

    @staticmethod
    def _colorize_depth(value, cmap='gray_r'):
        """Colorize depth map exactly as controlnet-zoe-depth-sdxl-1.0 expects."""
        if isinstance(value, torch.Tensor):
            value = value.detach().cpu().numpy()
        value = value.squeeze()
        invalid_mask = value == -99
        mask = np.logical_not(invalid_mask)
        vmin = np.percentile(value[mask], 2)
        vmax = np.percentile(value[mask], 85)
        if vmin != vmax:
            value = (value - vmin) / (vmax - vmin)
        else:
            value = value * 0.
        value[invalid_mask] = np.nan
        cmapper = matplotlib.cm.get_cmap(cmap)
        value = cmapper(value, bytes=True)
        img = value[...]
        img[invalid_mask] = (128, 128, 128, 255)
        img = img / 255
        img = np.power(img, 2.2)
        img = img * 255
        img = img.astype(np.uint8)
        return Image.fromarray(img)

    def render(self, image_path, prompt, negative_prompt=None,
               ai_influence=0.5, guidance_scale=7.5,
               depth_strength=-1, canny_override=-1, guide_end=1.0,
               steps=30, seed=None, width=1024, height=1024,
               lora_path=None, lora_weight=0.8,
               upscale_blend=None, upscale=True,
               progress_callback=None):
        """
        Single-pass full-resolution render with dual ControlNet.
        SDXL base + Canny + Depth, DPM++ 2M Karras, optional user LoRA,
        optional Real-ESRGAN 4x upscale.

        progress_callback(step, total, img_path_or_none): called each step.
        Returns: (output_path, total_elapsed)
        """
        if not self._loaded:
            raise RuntimeError("Models not loaded. Call load() first.")

        with self._render_lock:
            return self._render_impl(
                image_path, prompt,
                negative_prompt=negative_prompt,
                ai_influence=ai_influence,
                guidance_scale=guidance_scale,
                depth_strength=depth_strength,
                canny_override=canny_override,
                guide_end=guide_end,
                steps=steps,
                seed=seed,
                width=width,
                height=height,
                lora_path=lora_path,
                lora_weight=lora_weight,
                upscale_blend=upscale_blend,
                upscale=upscale,
                progress_callback=progress_callback,
            )

    def _render_impl(self, image_path, prompt, negative_prompt=None,
                     ai_influence=0.5, guidance_scale=7.5,
                     depth_strength=-1, canny_override=-1, guide_end=1.0,
                     steps=30, seed=None, width=1024, height=1024,
                     lora_path=None, lora_weight=0.8,
                     upscale_blend=None, upscale=True,
                     progress_callback=None):
        """Single-pass render implementation (v7)."""
        image_path = Path(image_path)
        neg = negative_prompt or DEFAULT_NEG_PROMPT
        prompt = self._truncate_prompt(prompt)
        neg    = self._truncate_prompt(neg)
        t0 = time.time()

        # --- Compute ControlNet scales ---
        t_geo = float(ai_influence)
        if canny_override >= 0:
            canny_scale = float(canny_override)
        else:
            canny_scale = 0.10 + t_geo * 0.80    # 0.10 → 0.90
        if depth_strength >= 0:
            depth_scale = float(depth_strength)
        else:
            depth_scale = 0.15 + t_geo * 0.15    # 0.15 → 0.30

        print(f"\n▶ Render: {image_path.name}")
        print(f"  Prompt: \"{prompt}\"")
        print(f"  Geo={ai_influence:.2f}  canny={canny_scale:.2f}  depth={depth_scale:.2f}  "
              f"cfg={guidance_scale}  guide_end={guide_end:.2f}")
        print(f"  steps={steps}  seed={seed or 'random'}  res={width}x{height}")

        # --- Extract conditioning ---
        viewport = Image.open(image_path).convert("RGB")
        print("  Extracting canny edges...")
        t_edge = time.time()
        canny_image = self.extract_canny(viewport)
        canny_resized = canny_image.resize((width, height), Image.BILINEAR)
        print(f"  Canny ready ({time.time() - t_edge:.2f}s)")

        if self._multi_cn:
            print("  Extracting depth map...")
            t_depth = time.time()
            depth_image = self.extract_depth(viewport)
            depth_resized = depth_image.resize((width, height), Image.BILINEAR)
            print(f"  Depth ready ({time.time() - t_depth:.1f}s)")
            control_images = [canny_resized, depth_resized]
            control_scales = [canny_scale, depth_scale]
        else:
            control_images = canny_resized
            control_scales = canny_scale

        # --- LoRA (user style) ---
        has_user_lora = self._ensure_user_lora(lora_path)
        if has_user_lora:
            self.pipe.enable_lora()
            self.pipe.set_adapters(["user_style"], adapter_weights=[lora_weight])
            print(f"  LoRA active: {Path(lora_path).name} @ {lora_weight:.2f}")
        else:
            self.pipe.disable_lora()
            if lora_path:
                print("  LoRA: requested but not loaded (see prior warning)")
            else:
                print("  LoRA: none")

        # --- Scheduler: DPM++ 2M Karras (single-pass default) ---
        self.pipe.scheduler = DPMSolverMultistepScheduler.from_config(
            self._base_scheduler_config,
            algorithm_type="dpmsolver++",
            use_karras_sigmas=True,
        )

        # --- Seed ---
        generator = None
        if seed is not None:
            generator = torch.Generator(device=self.pipe.device).manual_seed(seed)

        PROGRESS_DIR.mkdir(exist_ok=True)
        step_preview_path = str(PROGRESS_DIR / "current_step.png")

        def step_callback(pipe, step_index, timestep, callback_kwargs):
            step_num = step_index + 1
            print(f"  Step {step_num}/{steps}")
            img_path = None
            # Decode every step from step 2 onward for progressive preview
            if step_num >= 2:
                try:
                    latents = callback_kwargs["latents"]
                    with torch.no_grad():
                        decoded = pipe.vae.decode(
                            latents / pipe.vae.config.scaling_factor,
                            return_dict=False,
                        )[0]
                    decoded = (decoded / 2 + 0.5).clamp(0, 1)
                    decoded = decoded.cpu().permute(0, 2, 3, 1).float().numpy()
                    img = Image.fromarray((decoded[0] * 255).astype(np.uint8))
                    img.save(step_preview_path)  # overwrite same file
                    img_path = step_preview_path
                except Exception as e:
                    print(f"  Step decode error: {e}")
            if progress_callback:
                progress_callback(step_num, steps, img_path)
            return callback_kwargs

        # --- Generate (single pass, full resolution, full steps) ---
        print(f"  Generating (DPM++ 2M Karras, full-quality single-pass)...")
        t_gen = time.time()
        try:
            result = self.pipe(
                prompt=prompt,
                negative_prompt=neg,
                image=control_images,
                num_inference_steps=steps,
                controlnet_conditioning_scale=control_scales,
                control_guidance_end=float(guide_end),
                guidance_scale=float(guidance_scale),
                width=width,
                height=height,
                generator=generator,
                callback_on_step_end=step_callback,
            )
            final_image = result.images[0]
        finally:
            # Always deactivate LoRA for a clean state on the next render
            try:
                self.pipe.disable_lora()
            except Exception:
                pass

        s_gen = time.time() - t_gen
        print(f"  Generated ({s_gen:.1f}s)")

        # --- Upscale (Real-ESRGAN 4x) ---
        s_up = 0.0
        if not upscale:
            print("  Upscale skipped (disabled)")
        elif self._upscaler is not None:
            blend = float(upscale_blend) if upscale_blend is not None else ESRGAN_BLEND
            blend = max(0.0, min(1.0, blend))
            target_w, target_h = width * ESRGAN_SCALE, height * ESRGAN_SCALE
            print(f"  Upscaling {width}x{height} → {target_w}x{target_h} (blend={blend:.2f})...")
            t_up = time.time()
            try:
                lanczos_up = final_image.resize((target_w, target_h), Image.LANCZOS)
                img_array = np.array(final_image)
                esrgan_array, _ = self._upscaler.enhance(img_array, outscale=ESRGAN_SCALE)
                if blend >= 1.0:
                    final_image = Image.fromarray(esrgan_array)
                elif blend <= 0.0:
                    final_image = lanczos_up
                else:
                    blended = (blend * esrgan_array.astype(np.float32) +
                               (1.0 - blend) * np.array(lanczos_up, dtype=np.float32)
                               ).clip(0, 255).astype(np.uint8)
                    final_image = Image.fromarray(blended)
                s_up = time.time() - t_up
                print(f"  Upscale done ({s_up:.1f}s)")
            except Exception as e:
                print(f"  Upscale failed: {e}")
                s_up = 0.0
        else:
            print("  Upscale unavailable (Real-ESRGAN weights missing)")

        # --- Save output ---
        OUTPUT_DIR.mkdir(exist_ok=True)
        timestamp   = time.strftime("%Y%m%d_%H%M%S")
        safe_name   = image_path.stem[:20]
        safe_prompt = "".join(
            c if c.isalnum() or c in "-_" else "" for c in prompt
        )[:25]
        output_path = OUTPUT_DIR / f"{timestamp}_{safe_name}_{safe_prompt}.png"
        final_image.save(output_path)

        elapsed = time.time() - t0
        summary = f"Generate: {s_gen:.1f}s"
        if s_up > 0:
            summary += f"  |  Upscale: {s_up:.1f}s ({final_image.size[0]}x{final_image.size[1]})"
        print(f"  ✓ Render done in {elapsed:.1f}s  →  {output_path.name}")
        print(f"    {summary}")
        return output_path, elapsed

    # --- v7 single-pass: progressive render path removed. ---
    # Old render_progressive / _render_progressive_impl methods deleted; the
    # above render() now covers the full feature surface (ControlNet + LoRA
    # + ESRGAN) at full quality without a Stage-1 preview anchoring.

# ---------------------------------------------------------------------------
# Hot folder mode
# ---------------------------------------------------------------------------

def run_hot_folder(server, prompt, ai_influence, steps, seed, open_result):
    WATCH_DIR.mkdir(exist_ok=True)
    seen = set(p.name for p in WATCH_DIR.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg"))

    print(f"Watching: {WATCH_DIR}")
    print(f"  Prompt: \"{prompt}\"")
    print(f"  Steps: {steps}  AI Influence: {ai_influence}  Seed: {seed or 'random'}")
    print()
    print("Drop a viewport screenshot into the watched folder to trigger a render.")
    print("Press Ctrl+C to stop.\n")

    try:
        while True:
            current = set(
                p.name for p in WATCH_DIR.iterdir()
                if p.suffix.lower() in (".png", ".jpg", ".jpeg")
            )
            new_files = current - seen

            for name in sorted(new_files):
                path = WATCH_DIR / name
                time.sleep(0.5)
                try:
                    output_path, _ = server.render(
                        path, prompt,
                        ai_influence=ai_influence,
                        steps=steps,
                        seed=seed,
                    )
                    if open_result:
                        open_in_preview(output_path)
                except Exception as e:
                    print(f"  ERROR processing {name}: {e}")
                seen.add(name)

            time.sleep(POLL_INTERVAL)

    except KeyboardInterrupt:
        print("\nServer stopped.")


# ---------------------------------------------------------------------------
# Socket server mode
# ---------------------------------------------------------------------------

def _send_json(conn, data):
    msg = json.dumps(data).encode("utf-8")
    conn.sendall(struct.pack(">I", len(msg)) + msg)


def _recv_json(conn):
    raw_len = _recv_exact(conn, 4)
    if not raw_len:
        return None
    msg_len = struct.unpack(">I", raw_len)[0]
    raw_msg = _recv_exact(conn, msg_len)
    return json.loads(raw_msg.decode("utf-8"))


def _recv_exact(conn, n):
    data = b""
    while len(data) < n:
        chunk = conn.recv(n - len(data))
        if not chunk:
            return None
        data += chunk
    return data


def handle_client(conn, addr, server, presets, default_preset, default_ai_influence,
                  default_steps):
    """Handle one socket connection from the C4D plugin."""
    print(f"[socket] Connection from {addr}")
    try:
        req = _recv_json(conn)
        if req is None:
            return

        # Resolve prompt: combine preset style + user prompt
        user_prompt  = req.get("prompt", "").strip()
        preset_name  = req.get("preset", "none")
        preset_text  = presets.get(preset_name, "") if preset_name != "none" else ""

        if preset_text and user_prompt:
            prompt = f"{preset_text}, {user_prompt}"
        elif user_prompt:
            prompt = user_prompt
        elif preset_text:
            prompt = preset_text
        else:
            _send_json(conn, {"status": "error", "message": "No style or prompt — select a Style or type a prompt."})
            return

        image_path = req.get("image_path")
        if not image_path or not Path(image_path).exists():
            _send_json(conn, {"status": "error", "message": f"Image not found: {image_path}"})
            return

        neg_prompt     = req.get("negative_prompt", None)
        ai_influence   = float(req.get("strength", default_ai_influence))
        guidance_scale = float(req.get("guidance_scale", 7.5))
        depth_strength = float(req.get("depth_strength", -1))  # -1 = use auto
        steps          = int(req.get("steps", default_steps))
        seed           = req.get("seed")
        width          = int(req.get("width",  1024))
        height         = int(req.get("height", 1024))

        # --- Model swap (if requested) ---
        requested_model = req.get("model")
        if requested_model and requested_model in MODEL_ALLOWLIST:
            try:
                server.swap_model(requested_model)
            except Exception as e:
                _send_json(conn, {"status": "error",
                                  "message": f"Model swap failed: {e}"})
                return

        # --- v7 single-pass render (only path; 'mode' field is ignored) ---
        def on_progress(step, total, img_path=None):
            try:
                msg = {"type": "progress", "step": step, "total": total}
                if img_path:
                    msg["image_path"] = img_path
                _send_json(conn, msg)
            except Exception:
                pass

        lora_path       = req.get("lora_path")
        lora_weight     = float(req.get("lora_weight", 0.8))
        upscale_blend   = req.get("upscale_blend", None)
        if upscale_blend is not None:
            upscale_blend = float(upscale_blend)
        upscale_enabled = bool(req.get("upscale_enabled", True))
        canny_override  = float(req.get("canny_scale", -1))
        guide_end_val   = float(req.get("guide_end", 1.0))

        output_path, elapsed = server.render(
            image_path, prompt,
            negative_prompt=neg_prompt,
            ai_influence=ai_influence,
            guidance_scale=guidance_scale,
            depth_strength=depth_strength,
            canny_override=canny_override,
            guide_end=guide_end_val,
            steps=steps,
            seed=seed,
            width=width,
            height=height,
            lora_path=lora_path,
            lora_weight=lora_weight,
            upscale_blend=upscale_blend,
            upscale=upscale_enabled,
            progress_callback=on_progress,
        )

        _send_json(conn, {
            "status":      "ok",
            "output_path": str(output_path),
            "elapsed":     round(elapsed, 2),
        })

    except Exception as e:
        print(f"[socket] Error: {e}")
        try:
            _send_json(conn, {"status": "error", "message": str(e)})
        except Exception:
            pass
    finally:
        conn.close()


def run_socket_server(server, presets, default_preset, default_ai_influence,
                      default_steps, host, port, open_result):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((host, port))
    sock.listen(5)

    print(f"[socket] Listening on {host}:{port}")
    print("Waiting for connections from the C4D plugin...\n")

    try:
        while True:
            conn, addr = sock.accept()
            t = threading.Thread(
                target=handle_client,
                args=(conn, addr, server, presets, default_preset, default_ai_influence,
                      default_steps),
                daemon=True,
            )
            t.start()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        sock.close()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Daydream — Juggernaut XL AI IPR Server (v6)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python phase3_c4d_bridge_v6.py --server
  python phase3_c4d_bridge_v6.py --server --preset scifi_concept
  python phase3_c4d_bridge_v6.py --prompt "chrome surface, dramatic lighting" --steps 20
  python phase3_c4d_bridge_v6.py --list-presets
        """,
    )
    parser.add_argument("--preset",         default="brutalist",  help="Style preset name (default: brutalist)")
    parser.add_argument("--prompt",         default=None,        help="Custom prompt (overrides --preset)")
    parser.add_argument("--negative-prompt",default=None,        help="Negative prompt (default: built-in quality filter)")
    parser.add_argument("--strength",       type=float, default=0.5, help="AI influence 0.0-1.0 (default: 0.5)")
    parser.add_argument("--steps",          type=int,   default=20,  help="Inference steps (default: 20)")
    parser.add_argument("--seed",           type=int,   default=None,help="Random seed for reproducibility")
    parser.add_argument("--no-open",        action="store_true",     help="Don't open results in Preview.app")
    parser.add_argument("--server",         action="store_true",     help="Run as socket server for C4D plugin")
    parser.add_argument("--host",           default=DEFAULT_HOST,    help=f"Socket host (default: {DEFAULT_HOST})")
    parser.add_argument("--port",           type=int, default=DEFAULT_PORT, help=f"Socket port (default: {DEFAULT_PORT})")
    parser.add_argument("--list-presets",   action="store_true",     help="List available presets and exit")
    parser.add_argument("--list-loras",     action="store_true",     help="List available LoRAs and exit")
    parser.add_argument("--model",          default=DEFAULT_MODEL_KEY,
                        choices=list(MODEL_ALLOWLIST.keys()),
                        help=f"Base model (default: {DEFAULT_MODEL_KEY})")
    parser.add_argument("--single-gpu",     action="store_true",     help="Force single-GPU mode (disable dual-GPU)")
    args = parser.parse_args()

    presets = load_presets()

    if args.list_presets:
        print("Available presets:")
        for name, prompt in presets.items():
            print(f"  {name:12s}  {prompt}")
        return

    if args.list_loras:
        loras = scan_loras()
        if loras:
            print("Available LoRAs (.safetensors):")
            for p in loras:
                print(f"  {p.name}")
        else:
            print(f"No .safetensors files found in {LORAS_DIR}")
            print(f"Place LoRA files in: {LORAS_DIR}")
        return

    # Resolve prompt
    if args.prompt:
        prompt = args.prompt
    elif args.preset in presets:
        prompt = presets[args.preset]
    else:
        print(f"ERROR: Preset '{args.preset}' not found. Use --list-presets to see options.")
        sys.exit(1)

    # Load all models once
    server = AIRenderServer(
        force_single_gpu=args.single_gpu,
        model_key=args.model,
    )
    server.load()

    open_result = not args.no_open

    if args.server:
        run_socket_server(
            server, presets, args.preset,
            args.strength, args.steps,
            args.host, args.port, open_result,
        )
    else:
        run_hot_folder(
            server, prompt,
            args.strength, args.steps,
            args.seed, open_result,
        )


if __name__ == "__main__":
    main()
