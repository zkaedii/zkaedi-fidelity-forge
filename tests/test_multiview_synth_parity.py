"""
tests/test_multiview_synth_parity.py — Cross-provider schema parity tests.

Proves MockProvider and LocalProvider emit the same MultiviewResult schema.
Both providers target the Zero123++ v1.2 canonical angle set, so azimuths
and elevations must be identical regardless of which provider runs.

Test categories:
  - TestSchemaParityMockOnly: mock-only schema assertions (always runs, no GPU)
  - TestSchemaParityWithLocal: cross-provider comparison (gpu_heavy, skips if no CUDA)

LocalProvider fixture uses scope="module" — instantiated once, shared across
all tests in the module. Prevents model reload between tests and avoids the
free-VRAM re-check false-negative described in Module 2 lessons.

is_available() short-circuits True when self._pipeline is already loaded
(committed in local_provider.py at 6743efa), so repeated calls are safe
even if that invariant were needed here.
"""

from __future__ import annotations

import json
import pytest
import numpy as np
from PIL import Image

from multiview_synth import (
    CANONICAL_AZIMUTHS,
    CANONICAL_ELEVATIONS,
    MockProvider,
    MultiviewConfig,
    MultiviewResult,
    NUM_VIEWS,
    ViewMeta,
)


# ── CUDA detection (no top-level torch import) ──────────────────────────────

def _cuda_and_diffusers_available() -> bool:
    try:
        import torch
        if not torch.cuda.is_available():
            return False
        import diffusers  # noqa: F401
        return True
    except ImportError:
        return False


LOCAL_AVAILABLE = _cuda_and_diffusers_available()


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def sample_image() -> Image.Image:
    """Deterministic 64x64 test image, module-scoped for reuse."""
    rng = np.random.default_rng(42)
    arr = rng.integers(0, 255, (64, 64, 3), dtype=np.uint8)
    return Image.fromarray(arr, "RGB")


@pytest.fixture(scope="module")
def mock_result(sample_image: Image.Image) -> MultiviewResult:
    """Module-scoped MockProvider result — computed once, reused across tests."""
    provider = MockProvider()
    return provider.synthesize(sample_image, MultiviewConfig(seed=42))


@pytest.fixture(scope="module")
def loaded_local_provider():
    """Module-scoped LocalProvider — instantiated once, shared across all tests.

    Returns the provider if CUDA + diffusers are available.
    Skips ALL dependent tests with a clean reason if not.

    is_available() is called exactly once at fixture scope (not per-test),
    which respects the scope="module" invariant from Module 2 lessons.
    """
    if not LOCAL_AVAILABLE:
        pytest.skip(
            "LocalProvider requires CUDA + diffusers — local-arm tests skipped"
        )
    # Import here — lazy, not at module top level
    from multiview_synth.local_provider import LocalProvider
    provider = LocalProvider()
    if not provider.is_available():
        pytest.skip(
            "LocalProvider.is_available() returned False — "
            "VRAM insufficient or CUDA not functional"
        )
    return provider


@pytest.fixture(scope="module")
def local_result(
    loaded_local_provider,
    sample_image: Image.Image,
) -> MultiviewResult:
    """Module-scoped LocalProvider result — synthesize called exactly once."""
    return loaded_local_provider.synthesize(sample_image, MultiviewConfig(seed=42))


# ── Mock-only parity (always runs) ───────────────────────────────────────────

class TestSchemaParityMockOnly:
    """Schema self-consistency assertions on MockProvider output.

    These tests always run — no CUDA required. They prove:
    - The schema is correct on its own terms.
    - to_dict() is stable and JSON-serializable.
    - The mock output matches the canonical angle contract.
    """

    def test_image_count(self, mock_result: MultiviewResult):
        """Exactly 6 images."""
        assert len(mock_result.images) == NUM_VIEWS

    def test_view_count(self, mock_result: MultiviewResult):
        """Exactly 6 views."""
        assert len(mock_result.views) == NUM_VIEWS

    def test_to_dict_required_keys(self, mock_result: MultiviewResult):
        """to_dict() contains all required top-level keys."""
        d = mock_result.to_dict()
        required = {
            "provider_id", "seed", "is_deterministic",
            "num_views", "image_size", "views", "config", "extra",
        }
        assert required.issubset(d.keys()), (
            f"Missing keys: {required - d.keys()}"
        )

    def test_to_dict_view_keys(self, mock_result: MultiviewResult):
        """Each view dict contains all required keys."""
        d = mock_result.to_dict()
        view_required = {"index", "azimuth_deg", "elevation_deg", "fov_deg"}
        for i, v in enumerate(d["views"]):
            assert view_required.issubset(v.keys()), (
                f"View {i} missing keys: {view_required - v.keys()}"
            )

    def test_canonical_azimuths(self, mock_result: MultiviewResult):
        """Mock provider emits Zero123++ v1.2 canonical azimuths."""
        for i, view in enumerate(mock_result.views):
            assert view.azimuth_deg == CANONICAL_AZIMUTHS[i], (
                f"View {i}: azimuth {view.azimuth_deg} != {CANONICAL_AZIMUTHS[i]}"
            )

    def test_canonical_elevations(self, mock_result: MultiviewResult):
        """Mock provider emits Zero123++ v1.2 canonical elevations."""
        for i, view in enumerate(mock_result.views):
            assert view.elevation_deg == CANONICAL_ELEVATIONS[i], (
                f"View {i}: elevation {view.elevation_deg} != {CANONICAL_ELEVATIONS[i]}"
            )

    def test_provider_id_is_nonempty_string(self, mock_result: MultiviewResult):
        """provider_id is a non-empty string."""
        assert isinstance(mock_result.provider_id, str)
        assert len(mock_result.provider_id) > 0

    def test_to_dict_json_serializable(self, mock_result: MultiviewResult):
        """to_dict() round-trips through json.dumps without error."""
        d = mock_result.to_dict()
        serialized = json.dumps(d)
        assert isinstance(serialized, str)
        restored = json.loads(serialized)
        assert restored["provider_id"] == mock_result.provider_id
        assert restored["num_views"] == NUM_VIEWS


# ── Cross-provider parity (gpu_heavy — skips if no CUDA) ─────────────────────

@pytest.mark.gpu_heavy
class TestSchemaParityWithLocal:
    """Cross-provider schema parity: MockProvider vs LocalProvider.

    Skips cleanly when LocalProvider is unavailable (no CUDA, no diffusers,
    or insufficient VRAM). Uses module-scope fixtures to ensure LocalProvider
    is loaded exactly once.
    """

    def test_image_count_parity(
        self,
        mock_result: MultiviewResult,
        local_result: MultiviewResult,
    ):
        """Both providers return exactly 6 images."""
        assert len(mock_result.images) == len(local_result.images) == NUM_VIEWS

    def test_view_count_parity(
        self,
        mock_result: MultiviewResult,
        local_result: MultiviewResult,
    ):
        """Both providers return exactly 6 views."""
        assert len(mock_result.views) == len(local_result.views) == NUM_VIEWS

    def test_to_dict_key_set_parity(
        self,
        mock_result: MultiviewResult,
        local_result: MultiviewResult,
    ):
        """Both providers produce identical to_dict() key sets."""
        mock_d = mock_result.to_dict()
        local_d = local_result.to_dict()
        assert set(mock_d.keys()) == set(local_d.keys()), (
            f"Key mismatch: mock={set(mock_d.keys())} local={set(local_d.keys())}"
        )

    def test_azimuth_parity(
        self,
        mock_result: MultiviewResult,
        local_result: MultiviewResult,
    ):
        """Both providers use identical canonical azimuths."""
        for i in range(NUM_VIEWS):
            assert mock_result.views[i].azimuth_deg == local_result.views[i].azimuth_deg, (
                f"View {i} azimuth mismatch: "
                f"mock={mock_result.views[i].azimuth_deg} "
                f"local={local_result.views[i].azimuth_deg}"
            )

    def test_elevation_parity(
        self,
        mock_result: MultiviewResult,
        local_result: MultiviewResult,
    ):
        """Both providers use identical canonical elevations."""
        for i in range(NUM_VIEWS):
            assert mock_result.views[i].elevation_deg == local_result.views[i].elevation_deg, (
                f"View {i} elevation mismatch: "
                f"mock={mock_result.views[i].elevation_deg} "
                f"local={local_result.views[i].elevation_deg}"
            )

    def test_provider_id_distinct(
        self,
        mock_result: MultiviewResult,
        local_result: MultiviewResult,
    ):
        """Providers have distinct provider_id strings (both non-empty)."""
        assert mock_result.provider_id != local_result.provider_id
        assert len(mock_result.provider_id) > 0
        assert len(local_result.provider_id) > 0
