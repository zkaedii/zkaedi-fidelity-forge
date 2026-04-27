import json
import pytest
from pathlib import Path
from PIL import Image

from forge_ensemble import MockProvider, FalProvider, ForgeConfig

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

@pytest.fixture
def active_providers(monkeypatch):
    monkeypatch.setenv("FORGE_ENSEMBLE_CASSETTE_PATH", "tests/fixtures/fal_cassettes/trellis_success.json")
    return [MockProvider(), FalProvider()]

def test_provider_id_shape(active_providers):
    for p in active_providers:
        pid = p.provider_id
        assert isinstance(pid, str)
        assert len(pid) > 0
        # Should have some version suffix like v0.1
        assert "v0" in pid or "v1" in pid

def test_to_dict_key_parity(active_providers, mock_manifest_dir):
    cfg = ForgeConfig(seed=123)
    results = [p.reconstruct(mock_manifest_dir / "manifest.json", cfg) for p in active_providers]
    
    mock_keys = set(results[0].to_dict().keys())
    fal_keys = set(results[1].to_dict().keys())
    
    assert mock_keys == fal_keys
    assert "glb_bytes" not in mock_keys  # Ensure bytes are excluded

def test_glb_bytes_nonempty(active_providers, mock_manifest_dir):
    cfg = ForgeConfig(seed=123)
    for p in active_providers:
        res = p.reconstruct(mock_manifest_dir / "manifest.json", cfg)
        assert res.glb_bytes is not None
        assert len(res.glb_bytes) > 0
        assert res.glb_bytes.startswith(b"glTF")

def test_seed_propagation(active_providers, mock_manifest_dir):
    cfg = ForgeConfig(seed=456)
    for p in active_providers:
        res = p.reconstruct(mock_manifest_dir / "manifest.json", cfg)
        assert res.seed == 456

def test_extra_dict_shape(active_providers, mock_manifest_dir):
    cfg = ForgeConfig(seed=123)
    for p in active_providers:
        res = p.reconstruct(mock_manifest_dir / "manifest.json", cfg)
        assert isinstance(res.extra, dict)
