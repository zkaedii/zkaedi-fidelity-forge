"""
multiview_synth.local_provider — Zero123++ v1.2 local GPU provider.

Wraps the vendored Zero123++ pipeline for single-image → 6-view synthesis.
All heavy imports (torch, diffusers) are deferred to method bodies.
This module is importable on any Python 3.11+ system without torch installed.

v0.1 constraints:
    - Model: sudo-ai/zero123plus-v1.2 (HuggingFace)
    - Pipeline: vendored _zero123plus_pipeline.py (Apache 2.0)
    - VRAM budget: >= 6 GB free required
    - Output: 6 views at 320x320, fixed canonical angles
    - Determinism: structural (same views/angles), not byte-equal (CUDA)
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Union

from PIL import Image

from multiview_synth.provider import (
    CANONICAL_AZIMUTHS,
    CANONICAL_ELEVATIONS,
    MultiviewConfig,
    MultiviewProvider,
    MultiviewResult,
    NUM_VIEWS,
    ViewMeta,
)

if TYPE_CHECKING:
    import torch
    from diffusers import EulerAncestralDiscreteScheduler

logger = logging.getLogger(__name__)

# VRAM threshold: 6 GB minimum free memory to avoid OOM during inference.
# Zero123++ v1.2 uses ~5-6 GB; 6 GB threshold gives minimal headroom.
_VRAM_THRESHOLD_BYTES: int = 6 * 1024 * 1024 * 1024  # 6 GiB

# Zero123++ v1.2 output grid: 3 columns x 2 rows = 6 views
# Total output size: 960 (height) x 640 (width)
# Each tile: 320 x 320
_GRID_COLS: int = 3
_GRID_ROWS: int = 2
_TILE_W: int = 320
_TILE_H: int = 320
_OUTPUT_W: int = _GRID_COLS * _TILE_W  # 960
_OUTPUT_H: int = _GRID_ROWS * _TILE_H  # 640

# HuggingFace model ID
_MODEL_ID: str = "sudo-ai/zero123plus-v1.2"


class LocalProvider(MultiviewProvider):
    """Zero123++ v1.2 local GPU provider.

    Requires CUDA GPU with >= 6 GB free VRAM. Uses vendored pipeline
    to avoid network dependency at model-load time.

    The ~4 GB model is downloaded on first use and cached at the
    default HuggingFace cache location (~/.cache/huggingface/hub/).
    """

    def __init__(self) -> None:
        self._pipeline = None  # Lazy-loaded on first synthesize() call

    def provider_id(self) -> str:
        return "zero123pp-v1.2"

    def is_available(self) -> bool:
        """Check CUDA availability AND free VRAM >= 6 GB.

        Returns False (never raises) when:
        - torch is not installed
        - CUDA is not available
        - Free VRAM is below threshold AND model not yet loaded
        """
        try:
            import torch
        except ImportError:
            return False

        if not torch.cuda.is_available():
            return False

        # Model already loaded means available regardless of current free VRAM
        if self._pipeline is not None:
            return True

        try:
            free_vram, _total = torch.cuda.mem_get_info()
            if free_vram < _VRAM_THRESHOLD_BYTES:
                logger.warning(
                    "LocalProvider: insufficient VRAM. "
                    "Free: %.1f GB, required: %.1f GB",
                    free_vram / (1024**3),
                    _VRAM_THRESHOLD_BYTES / (1024**3),
                )
                return False
        except Exception:
            # mem_get_info can fail on some drivers; fall through
            logger.warning(
                "LocalProvider: could not query VRAM, assuming sufficient"
            )

        try:
            import diffusers  # noqa: F401
        except ImportError:
            return False

        return True

    def _load_pipeline(self) -> None:
        """Load the Zero123++ pipeline with vendored custom code.

        Downloads ~4 GB of model weights on first run. Subsequent runs
        use the HuggingFace cache.
        """
        import torch
        from diffusers import DiffusionPipeline, EulerAncestralDiscreteScheduler

        logger.info("Loading Zero123++ v1.2 from %s ...", _MODEL_ID)

        # Load with vendored pipeline class instead of custom_pipeline= HF lookup
        from multiview_synth._zero123plus_pipeline import Zero123PlusPipeline

        self._pipeline = Zero123PlusPipeline.from_pretrained(
            _MODEL_ID,
            torch_dtype=torch.float16,
        )

        # Configure scheduler per Zero123++ recommendations
        self._pipeline.scheduler = EulerAncestralDiscreteScheduler.from_config(
            self._pipeline.scheduler.config,
            timestep_spacing="trailing",
        )

        self._pipeline.to("cuda:0")
        logger.info("Zero123++ v1.2 loaded on cuda:0")

    def _slice_grid(self, grid_image: Image.Image) -> list[Image.Image]:
        """Slice a 960x640 grid image into 6 individual 320x320 views.

        Grid layout (Zero123++ v1.2):
            Row 0 (top):    view 0 (30°/20°)  | view 1 (90°/-10°)  | view 2 (150°/20°)
            Row 1 (bottom): view 3 (210°/-10°) | view 4 (270°/20°)  | view 5 (330°/-10°)
        """
        tiles: list[Image.Image] = []
        for row in range(_GRID_ROWS):
            for col in range(_GRID_COLS):
                left = col * _TILE_W
                upper = row * _TILE_H
                right = left + _TILE_W
                lower = upper + _TILE_H
                tile = grid_image.crop((left, upper, right, lower))
                tiles.append(tile)
        return tiles

    def synthesize(
        self,
        input_image: Union[Image.Image, Path],
        config: MultiviewConfig | None = None,
    ) -> MultiviewResult:
        """Generate 6 novel views from a single reference image.

        Downloads the model (~4 GB) on first invocation if not cached.

        Parameters
        ----------
        input_image : PIL.Image or Path
            Reference image. Converted to RGB internally.
        config : MultiviewConfig or None
            Generation config. If None, uses defaults.

        Returns
        -------
        MultiviewResult
            6 views at 320x320 with canonical camera angles.

        Raises
        ------
        RuntimeError
            If CUDA is unavailable, VRAM insufficient, or inference fails.
        """
        import torch

        if config is None:
            config = MultiviewConfig()

        # Load image from path if needed
        if isinstance(input_image, (str, Path)):
            path = Path(input_image)
            if not path.exists():
                raise FileNotFoundError(f"Input image not found: {path}")
            input_image = Image.open(path)

        input_image = input_image.convert("RGB")

        # Lazy-load pipeline
        if self._pipeline is None:
            if not self.is_available():
                raise RuntimeError(
                    "LocalProvider is not available. Check CUDA, VRAM (>= 6 GB), "
                    "and diffusers installation."
                )
            self._load_pipeline()

        # Set seed for structural reproducibility
        generator = torch.Generator(device="cuda:0").manual_seed(config.seed)

        # Run inference
        result = self._pipeline(
            input_image,
            guidance_scale=config.guidance_scale,
            num_inference_steps=28,
            width=_OUTPUT_W,
            height=_OUTPUT_H,
            generator=generator,
        )

        # Extract the grid image
        grid_image = result.images[0]

        # Slice into 6 individual views
        tiles = self._slice_grid(grid_image)

        # Resize to requested image_size if different from native 320
        if config.image_size != _TILE_W:
            tiles = [
                t.resize(
                    (config.image_size, config.image_size),
                    Image.Resampling.LANCZOS,
                )
                for t in tiles
            ]

        # Build view metadata
        views = [
            ViewMeta(
                index=i,
                azimuth_deg=CANONICAL_AZIMUTHS[i],
                elevation_deg=CANONICAL_ELEVATIONS[i],
            )
            for i in range(NUM_VIEWS)
        ]

        return MultiviewResult(
            images=tiles,
            views=views,
            provider_id=self.provider_id(),
            seed=config.seed,
            is_deterministic=False,  # CUDA non-determinism
            config=config,
            extra={
                "model_id": _MODEL_ID,
                "grid_size": [_OUTPUT_W, _OUTPUT_H],
                "native_tile_size": [_TILE_W, _TILE_H],
            },
        )
