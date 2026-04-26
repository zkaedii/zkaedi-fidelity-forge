"""
multiview_synth.mock_provider — Deterministic CPU-only fixture provider.

Generates gradient images with hue rotation per azimuth angle. No GPU,
no network, no heavy dependencies beyond NumPy and Pillow.

Determinism guarantee: same seed + same input → byte-identical PNG output.
"""

from __future__ import annotations

from pathlib import Path
from typing import Union

import numpy as np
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


def _input_fingerprint(image: Image.Image) -> int:
    """Derive a deterministic integer from the input image content."""
    thumb = image.copy()
    thumb.thumbnail((32, 32))
    thumb = thumb.convert("RGB")
    pixel_bytes = thumb.tobytes()
    return int(np.frombuffer(pixel_bytes, dtype=np.uint8).sum()) % (2**31)


def _make_gradient_image(
    width: int,
    height: int,
    hue: float,
    rng: np.random.Generator,
) -> Image.Image:
    """Create a gradient image with a base hue and seed-controlled noise."""
    h = (hue % 360.0) / 360.0

    rows = np.linspace(0.3, 1.0, height, dtype=np.float32)
    cols = np.linspace(0.5, 1.0, width, dtype=np.float32)
    saturation = np.outer(rows, np.ones(width, dtype=np.float32))
    value = np.outer(np.ones(height, dtype=np.float32), cols)

    h_arr = np.full((height, width), h, dtype=np.float32)
    c = value * saturation
    x = c * (1 - np.abs((h_arr * 6) % 2 - 1))
    m = value - c

    hi = (h_arr * 6).astype(np.int32) % 6
    r = np.where(hi == 0, c, np.where(hi == 1, x, np.where(
        hi == 2, 0, np.where(hi == 3, 0, np.where(hi == 4, x, c)))))
    g = np.where(hi == 0, x, np.where(hi == 1, c, np.where(
        hi == 2, c, np.where(hi == 3, x, np.where(hi == 4, 0, 0)))))
    b = np.where(hi == 0, 0, np.where(hi == 1, 0, np.where(
        hi == 2, x, np.where(hi == 3, c, np.where(hi == 4, c, x)))))

    r = ((r + m) * 255).clip(0, 255).astype(np.uint8)
    g = ((g + m) * 255).clip(0, 255).astype(np.uint8)
    b = ((b + m) * 255).clip(0, 255).astype(np.uint8)

    noise = rng.integers(0, 8, size=(height, width), dtype=np.uint8)
    r = np.clip(r.astype(np.int16) + noise - 4, 0, 255).astype(np.uint8)
    g = np.clip(g.astype(np.int16) + noise - 4, 0, 255).astype(np.uint8)
    b = np.clip(b.astype(np.int16) + noise - 4, 0, 255).astype(np.uint8)

    a = np.full((height, width), 255, dtype=np.uint8)
    rgba = np.stack([r, g, b, a], axis=-1)
    return Image.fromarray(rgba, "RGBA")


class MockProvider(MultiviewProvider):
    """Deterministic, CPU-only multiview provider for CI and testing."""

    def provider_id(self) -> str:
        return "mock"

    def is_available(self) -> bool:
        return True

    def synthesize(
        self,
        input_image: Union[Image.Image, Path],
        config: MultiviewConfig | None = None,
    ) -> MultiviewResult:
        if config is None:
            config = MultiviewConfig()

        if isinstance(input_image, (str, Path)):
            path = Path(input_image)
            if not path.exists():
                raise FileNotFoundError(f"Input image not found: {path}")
            input_image = Image.open(path).convert("RGB")
        elif not isinstance(input_image, Image.Image):
            raise TypeError(
                f"input_image must be PIL.Image.Image or Path, "
                f"got {type(input_image).__name__}"
            )
        else:
            input_image = input_image.convert("RGB")

        fingerprint = _input_fingerprint(input_image)
        combined_seed = (config.seed + fingerprint) % (2**31)
        rng = np.random.default_rng(combined_seed)

        images: list[Image.Image] = []
        views: list[ViewMeta] = []

        for i in range(NUM_VIEWS):
            azimuth = CANONICAL_AZIMUTHS[i]
            elevation = CANONICAL_ELEVATIONS[i]
            hue = (azimuth + rng.uniform(0, 30)) % 360

            img = _make_gradient_image(
                width=config.image_size,
                height=config.image_size,
                hue=hue,
                rng=rng,
            )
            images.append(img)
            views.append(ViewMeta(
                index=i,
                azimuth_deg=azimuth,
                elevation_deg=elevation,
            ))

        return MultiviewResult(
            images=images,
            views=views,
            provider_id=self.provider_id(),
            seed=config.seed,
            is_deterministic=True,
            config=config,
            extra={"fingerprint": fingerprint},
        )
