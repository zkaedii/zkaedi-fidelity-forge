"""
multiview_synth.provider — Abstract base class and data types for novel-view synthesis.

This module defines the provider-agnostic interface that all multiview
synthesis backends must implement. Downstream modules (forge_ensemble,
bake_pipeline, etc.) import only from this module's public types.

v0.1 contract: N=6 fixed. Providers that don't natively produce 6 views
must declare incompatibility — no padding, no resampling.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from pathlib import Path
from typing import Union

from PIL import Image


# ── Fixed view angles (Zero123++ v1.2 canonical) ───────────────────────────
CANONICAL_AZIMUTHS: tuple[float, ...] = (30.0, 90.0, 150.0, 210.0, 270.0, 330.0)
CANONICAL_ELEVATIONS: tuple[float, ...] = (20.0, -10.0, 20.0, -10.0, 20.0, -10.0)
NUM_VIEWS: int = 6


@dataclass(frozen=True)
class ViewMeta:
    """Camera parameters for a single synthesized view."""
    index: int
    azimuth_deg: float
    elevation_deg: float
    fov_deg: float = 30.0


@dataclass(frozen=True)
class MultiviewConfig:
    """Provider-agnostic generation configuration."""
    num_views: int = NUM_VIEWS
    seed: int = 42
    image_size: int = 320
    guidance_scale: float = 4.0

    def __post_init__(self) -> None:
        if self.num_views != NUM_VIEWS:
            raise ValueError(
                f"v0.1 contract: num_views must be {NUM_VIEWS}, "
                f"got {self.num_views}. Variable view counts are "
                f"deferred to v0.2."
            )


@dataclass(frozen=True)
class MultiviewResult:
    """Unified output from any provider."""
    images: list[Image.Image]
    views: list[ViewMeta]
    provider_id: str
    seed: int
    is_deterministic: bool
    config: MultiviewConfig
    extra: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if len(self.images) != NUM_VIEWS:
            raise ValueError(
                f"MultiviewResult requires exactly {NUM_VIEWS} images, "
                f"got {len(self.images)}"
            )
        if len(self.views) != NUM_VIEWS:
            raise ValueError(
                f"MultiviewResult requires exactly {NUM_VIEWS} views, "
                f"got {len(self.views)}"
            )
        if len(self.images) != len(self.views):
            raise ValueError(
                f"images ({len(self.images)}) and views ({len(self.views)}) "
                f"must have equal length"
            )

    def to_dict(self) -> dict:
        """JSON-serializable form for manifest / seal consumption."""
        return {
            "provider_id": self.provider_id,
            "seed": self.seed,
            "is_deterministic": self.is_deterministic,
            "num_views": len(self.images),
            "image_size": [
                self.images[0].width, self.images[0].height
            ] if self.images else [0, 0],
            "views": [
                {
                    "index": v.index,
                    "azimuth_deg": v.azimuth_deg,
                    "elevation_deg": v.elevation_deg,
                    "fov_deg": v.fov_deg,
                }
                for v in self.views
            ],
            "config": {
                "num_views": self.config.num_views,
                "seed": self.config.seed,
                "image_size": self.config.image_size,
                "guidance_scale": self.config.guidance_scale,
            },
            "extra": self.extra,
        }


class MultiviewProvider(abc.ABC):
    """Abstract base class for novel-view synthesis providers."""

    @abc.abstractmethod
    def provider_id(self) -> str: ...

    @abc.abstractmethod
    def synthesize(
        self,
        input_image: Union[Image.Image, Path],
        config: MultiviewConfig | None = None,
    ) -> MultiviewResult: ...

    @abc.abstractmethod
    def is_available(self) -> bool: ...
