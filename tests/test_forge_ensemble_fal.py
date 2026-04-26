import os
import json
import pytest
from pathlib import Path
from PIL import Image

from forge_ensemble import FalProvider, ForgeConfig
from forge_ensemble.fal_provider import FalApiError

@pytest.fixture
def clean_env(monkeypatch):
    monkeypatch.delenv("FAL_KEY", raising=False)
    monkeypatch.delenv("FORGE_ENSEMBLE_CASSETTE_PATH", raising=False)

@pytest.fixture
def mock_manifest_dir(tmp_path):
    manifest = {
        "manifest_schema_version": "0.1",
        "result": {
            "provider_id": "test",
            "seed": 42,
            "is_deterministic": True,
            "num_views": 6,
            "image_size": [128, 128],
            "views": [{"azimuth": i*60, "elevation": 0, "filename": f"view_{i}.png"} for i in range(6)],
            "config": {},
            "extra": {}
        }
    }
    manifest_path = tmp_path / "manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f)
    
    for i in range(6):
        img = Image.new("RGB", (128, 128), color="red")
        img.save(tmp_path / f"view_{i}.png")
    
    return tmp_path

def test_fal_provider_id():
    p = FalProvider()
    assert p.provider_id == "fal-trellis-v0.1"

def test_fal_is_available_with_cassette(clean_env, monkeypatch):
    p = FalProvider()
    monkeypatch.setenv("FORGE_ENSEMBLE_CASSETTE_PATH", "tests/fixtures/fal_cassettes/trellis_success.json")
    assert p.is_available() is True

def test_fal_is_available_without_key_or_cassette(clean_env):
    p = FalProvider()
    assert p.is_available() is False


def test_fal_reconstruct_cassette_happy_path(clean_env, monkeypatch, mock_manifest_dir):
    p = FalProvider()
    monkeypatch.setenv("FORGE_ENSEMBLE_CASSETTE_PATH", "tests/fixtures/fal_cassettes/trellis_success.json")
    
    res = p.reconstruct(mock_manifest_dir / "manifest.json", ForgeConfig(seed=123))
    assert res.provider_id == "fal-trellis-v0.1"
    assert res.seed == 123
    assert not res.is_deterministic
    assert res.glb_bytes.startswith(b"glTF")
    assert res.extra["fal_request_id"] == "test-req-123"

def test_fal_reconstruct_cassette_error(clean_env, monkeypatch, mock_manifest_dir):
    p = FalProvider()
    monkeypatch.setenv("FORGE_ENSEMBLE_CASSETTE_PATH", "tests/fixtures/fal_cassettes/trellis_error.json")
    
    with pytest.raises(FalApiError, match="HTTP 401"):
        p.reconstruct(mock_manifest_dir / "manifest.json", ForgeConfig(seed=123))

@pytest.mark.live_fal
def test_fal_reconstruct_live(clean_env, monkeypatch, mock_manifest_dir):
    p = FalProvider()
    # When running --live-fal, we assume FAL_KEY is passed from env by the user running it
    if not os.environ.get("FAL_KEY"):
        pytest.skip("FAL_KEY not set for live test")
    
    res = p.reconstruct(mock_manifest_dir / "manifest.json", ForgeConfig(seed=123))
    assert res.provider_id == "fal-trellis-v0.1"
    assert res.glb_bytes.startswith(b"glTF")
