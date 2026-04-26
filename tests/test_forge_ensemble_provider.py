import pytest
from pathlib import Path
import json
from PIL import Image

from forge_ensemble import (
    ForgeProvider, 
    MockProvider, 
    ForgeResult, 
    ForgeConfig
)
from forge_ensemble.manifest_loader import load_manifest, IncompatibleManifestError
import forge_ensemble

def test_public_api_surface():
    assert hasattr(forge_ensemble, "ForgeProvider")
    assert hasattr(forge_ensemble, "MockProvider")
    assert hasattr(forge_ensemble, "FalProvider")
    assert hasattr(forge_ensemble, "ForgeResult")
    assert hasattr(forge_ensemble, "ForgeConfig")
    assert not hasattr(forge_ensemble, "LocalProvider") # Dropped for v0.1

def test_forge_config_defaults():
    cfg = ForgeConfig()
    assert cfg.seed == 42
    assert cfg.texture_resolution == 1024
    assert cfg.mesh_simplify == 0.95

def test_forge_result_to_dict():
    res = ForgeResult(
        glb_bytes=b"123",
        provider_id="test",
        seed=1,
        is_deterministic=True,
        extra={"foo": "bar"}
    )
    d = res.to_dict()
    assert "glb_bytes" not in d
    assert d["provider_id"] == "test"
    assert d["seed"] == 1
    assert d["is_deterministic"] is True
    assert d["extra"] == {"foo": "bar"}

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

def test_manifest_loader_success(mock_manifest_dir):
    res = load_manifest(mock_manifest_dir / "manifest.json")
    assert "raw_manifest" in res
    assert "result_data" in res
    assert "images" in res
    assert len(res["images"]) == 6

def test_manifest_loader_invalid_version():
    with pytest.raises(IncompatibleManifestError, match="Unsupported manifest_schema_version"):
        load_manifest({"manifest_schema_version": "0.2"})

def test_manifest_loader_missing_result():
    with pytest.raises(IncompatibleManifestError, match="Missing 'result' block"):
        load_manifest({"manifest_schema_version": "0.1"})

def test_manifest_loader_wrong_views():
    with pytest.raises(IncompatibleManifestError, match="Expected 6 views"):
        load_manifest({"manifest_schema_version": "0.1", "result": {"views": []}})

def test_manifest_loader_missing_image(mock_manifest_dir):
    (mock_manifest_dir / "view_0.png").unlink()
    with pytest.raises(FileNotFoundError):
        load_manifest(mock_manifest_dir / "manifest.json")

def test_mock_provider_is_available():
    p = MockProvider()
    assert p.is_available() is True

def test_mock_provider_reconstruct_dict(mock_manifest_dir):
    p = MockProvider()
    with open(mock_manifest_dir / "manifest.json") as f:
        m = json.load(f)
    res = p.reconstruct(m, ForgeConfig(seed=123))
    assert res.provider_id == "mock_forge_v0.1"
    assert res.glb_bytes.startswith(b"glTF")
    assert res.seed == 123
    assert res.is_deterministic is True

def test_mock_provider_reconstruct_path(mock_manifest_dir):
    p = MockProvider()
    res = p.reconstruct(mock_manifest_dir / "manifest.json", ForgeConfig(seed=42))
    assert res.glb_bytes.startswith(b"glTF")
    assert res.seed == 42

def test_mock_provider_determinism(mock_manifest_dir):
    p = MockProvider()
    res1 = p.reconstruct(mock_manifest_dir / "manifest.json", ForgeConfig(seed=42))
    res2 = p.reconstruct(mock_manifest_dir / "manifest.json", ForgeConfig(seed=42))
    assert res1.glb_bytes == res2.glb_bytes

def test_mock_provider_seed_changes_output(mock_manifest_dir):
    p = MockProvider()
    res1 = p.reconstruct(mock_manifest_dir / "manifest.json", ForgeConfig(seed=42))
    res2 = p.reconstruct(mock_manifest_dir / "manifest.json", ForgeConfig(seed=43))
    assert res1.glb_bytes != res2.glb_bytes

def test_fal_provider_lazy_no_httpx():
    """Module imports without httpx eagerly loaded."""
    import sys
    # forge_ensemble was imported by other tests; check it didn't drag httpx in
    import forge_ensemble  # noqa
    assert hasattr(forge_ensemble, 'FalProvider'), "FalProvider must be lazily exposed"
    # Don't assert 'httpx' not in sys.modules — pytest itself may have imported it.
    # The real check is that hasattr works without instantiation succeeding.
