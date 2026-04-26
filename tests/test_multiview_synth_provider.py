"""
tests/test_multiview_synth_provider.py — Interface + MockProvider tests.

Runs on CPU-only CI. No GPU, no network, no heavy dependencies.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from multiview_synth import (
    CANONICAL_AZIMUTHS,
    CANONICAL_ELEVATIONS,
    MockProvider,
    MultiviewConfig,
    MultiviewProvider,
    MultiviewResult,
    NUM_VIEWS,
    ViewMeta,
)


@pytest.fixture
def mock_provider() -> MockProvider:
    return MockProvider()


@pytest.fixture
def sample_image() -> Image.Image:
    rng = np.random.default_rng(99)
    arr = rng.integers(0, 255, (64, 64, 3), dtype=np.uint8)
    return Image.fromarray(arr, "RGB")


@pytest.fixture
def sample_image_path(tmp_path: Path, sample_image: Image.Image) -> Path:
    p = tmp_path / "test_input.png"
    sample_image.save(str(p))
    return p


class TestABCContract:
    def test_cannot_instantiate_abc(self):
        with pytest.raises(TypeError):
            MultiviewProvider()  # type: ignore

    def test_mock_is_subclass(self, mock_provider: MockProvider):
        assert isinstance(mock_provider, MultiviewProvider)


class TestMultiviewConfig:
    def test_default_config(self):
        config = MultiviewConfig()
        assert config.num_views == 6
        assert config.seed == 42
        assert config.image_size == 320
        assert config.guidance_scale == 4.0

    def test_n6_enforcement(self):
        with pytest.raises(ValueError, match="num_views must be 6"):
            MultiviewConfig(num_views=8)

    def test_n1_enforcement(self):
        with pytest.raises(ValueError, match="num_views must be 6"):
            MultiviewConfig(num_views=1)

    def test_custom_seed(self):
        config = MultiviewConfig(seed=123)
        assert config.seed == 123


class TestViewMeta:
    def test_default_fov(self):
        v = ViewMeta(index=0, azimuth_deg=30.0, elevation_deg=20.0)
        assert v.fov_deg == 30.0

    def test_frozen(self):
        v = ViewMeta(index=0, azimuth_deg=30.0, elevation_deg=20.0)
        with pytest.raises(AttributeError):
            v.index = 1  # type: ignore


class TestMockProviderSynthesis:
    def test_provider_id(self, mock_provider: MockProvider):
        assert mock_provider.provider_id() == "mock"

    def test_is_available(self, mock_provider: MockProvider):
        assert mock_provider.is_available() is True

    def test_synthesize_from_image(
        self, mock_provider: MockProvider, sample_image: Image.Image
    ):
        result = mock_provider.synthesize(sample_image)
        assert isinstance(result, MultiviewResult)
        assert len(result.images) == 6
        assert len(result.views) == 6
        assert result.provider_id == "mock"
        assert result.is_deterministic is True

    def test_synthesize_from_path(
        self, mock_provider: MockProvider, sample_image_path: Path
    ):
        result = mock_provider.synthesize(sample_image_path)
        assert len(result.images) == 6
        assert result.provider_id == "mock"

    def test_canonical_angles(
        self, mock_provider: MockProvider, sample_image: Image.Image
    ):
        result = mock_provider.synthesize(sample_image)
        for i, view in enumerate(result.views):
            assert view.index == i
            assert view.azimuth_deg == CANONICAL_AZIMUTHS[i]
            assert view.elevation_deg == CANONICAL_ELEVATIONS[i]

    def test_image_size(
        self, mock_provider: MockProvider, sample_image: Image.Image
    ):
        config = MultiviewConfig(image_size=128)
        result = mock_provider.synthesize(sample_image, config=config)
        for img in result.images:
            assert img.width == 128
            assert img.height == 128

    def test_determinism_byte_equal(
        self, mock_provider: MockProvider, sample_image: Image.Image
    ):
        config = MultiviewConfig(seed=77)
        r1 = mock_provider.synthesize(sample_image, config=config)
        r2 = mock_provider.synthesize(sample_image, config=config)
        for i in range(NUM_VIEWS):
            assert r1.images[i].tobytes() == r2.images[i].tobytes(), (
                f"View {i} not byte-equal across runs"
            )

    def test_different_seed_different_output(
        self, mock_provider: MockProvider, sample_image: Image.Image
    ):
        r1 = mock_provider.synthesize(sample_image, MultiviewConfig(seed=1))
        r2 = mock_provider.synthesize(sample_image, MultiviewConfig(seed=2))
        any_different = any(
            r1.images[i].tobytes() != r2.images[i].tobytes()
            for i in range(NUM_VIEWS)
        )
        assert any_different

    def test_different_input_different_output(self, mock_provider: MockProvider):
        rng1 = np.random.default_rng(100)
        rng2 = np.random.default_rng(200)
        img1 = Image.fromarray(
            rng1.integers(0, 255, (64, 64, 3), dtype=np.uint8), "RGB"
        )
        img2 = Image.fromarray(
            rng2.integers(0, 255, (64, 64, 3), dtype=np.uint8), "RGB"
        )
        config = MultiviewConfig(seed=42)
        r1 = mock_provider.synthesize(img1, config=config)
        r2 = mock_provider.synthesize(img2, config=config)
        any_different = any(
            r1.images[i].tobytes() != r2.images[i].tobytes()
            for i in range(NUM_VIEWS)
        )
        assert any_different


class TestMultiviewResult:
    def test_result_wrong_image_count(self):
        images = [Image.new("RGB", (32, 32)) for _ in range(3)]
        views = [
            ViewMeta(index=i, azimuth_deg=float(i * 60), elevation_deg=0.0)
            for i in range(3)
        ]
        with pytest.raises(ValueError, match="exactly 6 images"):
            MultiviewResult(
                images=images,
                views=views,
                provider_id="test",
                seed=0,
                is_deterministic=True,
                config=MultiviewConfig(),
            )

    def test_to_dict_shape(
        self, mock_provider: MockProvider, sample_image: Image.Image
    ):
        result = mock_provider.synthesize(sample_image)
        d = result.to_dict()
        json_str = json.dumps(d)
        assert isinstance(json_str, str)
        assert d["provider_id"] == "mock"
        assert d["seed"] == 42
        assert d["is_deterministic"] is True
        assert d["num_views"] == 6
        assert len(d["views"]) == 6
        assert len(d["image_size"]) == 2
        for v in d["views"]:
            assert "index" in v
            assert "azimuth_deg" in v
            assert "elevation_deg" in v
            assert "fov_deg" in v
        assert d["config"]["num_views"] == 6
        assert d["config"]["seed"] == 42


class TestErrorHandling:
    def test_missing_file(self, mock_provider: MockProvider):
        with pytest.raises(FileNotFoundError):
            mock_provider.synthesize(Path("/nonexistent/image.png"))

    def test_wrong_input_type(self, mock_provider: MockProvider):
        with pytest.raises(TypeError, match="PIL.Image.Image or Path"):
            mock_provider.synthesize(42)  # type: ignore
