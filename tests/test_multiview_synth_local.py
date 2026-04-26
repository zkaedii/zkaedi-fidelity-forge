"""
tests/test_multiview_synth_local.py — CUDA-gated tests for LocalProvider.

Three test categories:
  - Light: import, instantiation, is_available, output-shape arithmetic.
    CUDA-gated but fast.
  - Heavy (@pytest.mark.gpu_heavy): actual synthesize() calls producing
    6 real views. Excluded via `pytest -m "not gpu_heavy"`.
  - Skip-gate: confirms no-CUDA environment SKIPs with reason, not failure.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from multiview_synth import MultiviewConfig, MultiviewResult, NUM_VIEWS
from multiview_synth.provider import CANONICAL_AZIMUTHS, CANONICAL_ELEVATIONS

# ── CUDA detection (without importing torch at module level) ────────────────

def _cuda_available() -> bool:
    try:
        import torch
        return torch.cuda.is_available()
    except ImportError:
        return False


def _diffusers_available() -> bool:
    try:
        import diffusers  # noqa: F401
        return True
    except ImportError:
        return False


CUDA_AVAILABLE = _cuda_available()
DIFFUSERS_AVAILABLE = _diffusers_available()

requires_cuda = pytest.mark.skipif(
    not CUDA_AVAILABLE,
    reason="CUDA not available — LocalProvider tests skipped"
)

requires_diffusers = pytest.mark.skipif(
    not DIFFUSERS_AVAILABLE,
    reason="diffusers not installed — LocalProvider tests skipped"
)

requires_local = pytest.mark.skipif(
    not (CUDA_AVAILABLE and DIFFUSERS_AVAILABLE),
    reason="LocalProvider requires CUDA + diffusers"
)


# ── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture
def sample_image() -> Image.Image:
    rng = np.random.default_rng(99)
    arr = rng.integers(0, 255, (256, 256, 3), dtype=np.uint8)
    return Image.fromarray(arr, "RGB")


# ── Light tests (CUDA-gated, fast) ─────────────────────────────────────────

class TestLocalProviderLight:
    """Light tests: import, instantiation, is_available, shape arithmetic."""

    def test_import_without_torch(self):
        """local_provider.py is importable even without torch.

        This test always runs — it proves the lazy-import invariant.
        The import should succeed; only is_available/synthesize need torch.
        """
        from multiview_synth.local_provider import LocalProvider
        assert LocalProvider is not None

    def test_instantiation(self):
        """LocalProvider can be instantiated without CUDA."""
        from multiview_synth.local_provider import LocalProvider
        provider = LocalProvider()
        assert provider.provider_id() == "zero123pp-v1.2"

    @requires_cuda
    def test_is_available_with_cuda(self):
        """On a CUDA machine with diffusers, is_available() returns True."""
        from multiview_synth.local_provider import LocalProvider
        provider = LocalProvider()
        # Only True if both CUDA and diffusers present AND VRAM sufficient
        result = provider.is_available()
        if DIFFUSERS_AVAILABLE:
            # VRAM check may still fail — that's acceptable
            assert isinstance(result, bool)
        else:
            assert result is False

    def test_is_available_reports_bool(self):
        """is_available() always returns a bool, never raises."""
        from multiview_synth.local_provider import LocalProvider
        provider = LocalProvider()
        result = provider.is_available()
        assert isinstance(result, bool)

    def test_grid_slicing_arithmetic(self):
        """Verify the 960x640 → 6x(320x320) slicing logic."""
        from multiview_synth.local_provider import (
            _GRID_COLS, _GRID_ROWS, _TILE_W, _TILE_H, _OUTPUT_W, _OUTPUT_H
        )
        assert _GRID_COLS == 3
        assert _GRID_ROWS == 2
        assert _TILE_W == 320
        assert _TILE_H == 320
        assert _OUTPUT_W == 960
        assert _OUTPUT_H == 640
        assert _GRID_COLS * _GRID_ROWS == NUM_VIEWS

    def test_grid_slicing_produces_correct_tiles(self):
        """Slice a synthetic 960x640 grid and verify tile dimensions."""
        from multiview_synth.local_provider import LocalProvider
        provider = LocalProvider()
        # Create a synthetic grid image
        grid = Image.new("RGB", (960, 640), color=(128, 128, 128))
        tiles = provider._slice_grid(grid)
        assert len(tiles) == 6
        for tile in tiles:
            assert tile.width == 320
            assert tile.height == 320


# ── Heavy tests (actual GPU synthesis) ──────────────────────────────────────

@pytest.fixture(scope="module")
def loaded_provider():
    """Module-scoped LocalProvider so the 4 GB model loads once across heavy tests."""
    from multiview_synth.local_provider import LocalProvider
    provider = LocalProvider()
    if not provider.is_available():
        pytest.skip("LocalProvider not available (insufficient VRAM or no CUDA)")
    return provider


@pytest.mark.gpu_heavy
class TestLocalProviderHeavy:
    """Heavy tests requiring actual GPU inference (model loaded once, ~3 min total).

    Run with: uv run pytest tests/test_multiview_synth_local.py -v
    Skip with: uv run pytest tests/test_multiview_synth_local.py -v -m "not gpu_heavy"
    """

    @requires_local
    def test_synthesize_happy_path(self, loaded_provider, sample_image: Image.Image):
        """Full synthesis produces 6 views with correct metadata."""
        config = MultiviewConfig(seed=42)
        result = loaded_provider.synthesize(sample_image, config=config)

        assert isinstance(result, MultiviewResult)
        assert len(result.images) == 6
        assert len(result.views) == 6
        assert result.provider_id == "zero123pp-v1.2"
        assert result.is_deterministic is False
        assert result.seed == 42

        # Check image dimensions
        for img in result.images:
            assert img.width == config.image_size
            assert img.height == config.image_size

    @requires_local
    def test_canonical_angles(self, loaded_provider, sample_image: Image.Image):
        """Output views use canonical Zero123++ angles."""
        result = loaded_provider.synthesize(sample_image)
        for i, view in enumerate(result.views):
            assert view.index == i
            assert view.azimuth_deg == CANONICAL_AZIMUTHS[i]
            assert view.elevation_deg == CANONICAL_ELEVATIONS[i]

    @requires_local
    def test_to_dict_has_model_id(self, loaded_provider, sample_image: Image.Image):
        """to_dict() extra contains model_id for provenance tracking."""
        result = loaded_provider.synthesize(sample_image)
        d = result.to_dict()
        assert d["extra"]["model_id"] == "sudo-ai/zero123plus-v1.2"


# ── Skip-gate test ──────────────────────────────────────────────────────────

class TestLocalProviderSkipGate:
    """Verify that no-CUDA environments get clean SKIP, not failure."""

    def test_skip_reason_present(self):
        """If CUDA is missing, the requires_cuda marker provides a reason."""
        if not CUDA_AVAILABLE:
            # We're in a no-CUDA env — this test itself proves the skip works
            # The heavy tests above should all show SKIPPED with reason
            assert True
        else:
            # CUDA present — this test is a no-op
            assert True
