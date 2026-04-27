import json
import pytest
from pathlib import Path
from PIL import Image

import multiview_synth
import forge_ensemble
from forge_ensemble.manifest_loader import IncompatibleManifestError

def _dump_multiview_result(result, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    
    result_dict = result.to_dict()
    
    # Write the views out and update result_dict
    new_views = []
    for idx, (img, view) in enumerate(zip(result.images, result.views)):
        filename = f"view_{idx}.png"
        img.save(out_dir / filename)
        new_views.append({
            "azimuth": view.azimuth_deg,
            "elevation": view.elevation_deg,
            "filename": filename
        })
    
    result_dict["views"] = new_views
    
    manifest = {
        "manifest_schema_version": "0.1",
        "result": result_dict
    }
    
    with open(out_dir / "manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)
        
    return out_dir / "manifest.json"

@pytest.fixture
def smoke_input():
    # Provide a simple 128x128 image for the smoke tests
    img = Image.new("RGB", (128, 128), color="blue")
    return img

def test_mock_multiview_to_mock_forge(tmp_path, smoke_input):
    # 1. Synthesize 6 views using Module 2 MockProvider
    mv_provider = multiview_synth.MockProvider()
    mv_result = mv_provider.synthesize(smoke_input)
    
    # 2. Write them to disk to simulate CLI behavior
    manifest_path = _dump_multiview_result(mv_result, tmp_path / "mv_out")
    
    # 3. Reconstruct using Module 3 MockProvider
    forge_provider = forge_ensemble.MockProvider()
    forge_config = forge_ensemble.ForgeConfig(seed=777)
    forge_result = forge_provider.reconstruct(manifest_path, forge_config)
    
    # 4. Assertions
    assert isinstance(forge_result, forge_ensemble.ForgeResult)
    assert forge_result.glb_bytes is not None
    assert len(forge_result.glb_bytes) > 0
    assert forge_result.provider_id == "mock_forge_v0.1"
    # Ensure source manifest was used properly via the mock_hash
    assert "mock_hash" in forge_result.extra
    assert forge_result.is_deterministic is True

def test_mock_multiview_to_fal_cassette(tmp_path, smoke_input, monkeypatch):
    # 1. Synthesize 6 views
    mv_provider = multiview_synth.MockProvider()
    mv_result = mv_provider.synthesize(smoke_input)
    
    # 2. Write them to disk
    manifest_path = _dump_multiview_result(mv_result, tmp_path / "mv_out_fal")
    
    # 3. Setup Cassette for FalProvider
    monkeypatch.setenv("FORGE_ENSEMBLE_CASSETTE_PATH", "tests/fixtures/fal_cassettes/trellis_success.json")
    
    # 4. Reconstruct using Module 3 FalProvider
    forge_provider = forge_ensemble.FalProvider()
    forge_config = forge_ensemble.ForgeConfig(seed=999)
    forge_result = forge_provider.reconstruct(manifest_path, forge_config)
    
    # 5. Assertions
    assert isinstance(forge_result, forge_ensemble.ForgeResult)
    assert forge_result.glb_bytes is not None
    assert len(forge_result.glb_bytes) > 0
    assert forge_result.provider_id == "fal-trellis-v0.1"
    assert forge_result.extra.get("fal_request_id") == "test-req-123"

def test_schema_version_mismatch(tmp_path, smoke_input):
    # 1. Synthesize 6 views
    mv_provider = multiview_synth.MockProvider()
    mv_result = mv_provider.synthesize(smoke_input)
    
    out_dir = tmp_path / "mv_out_bad_schema"
    out_dir.mkdir(parents=True, exist_ok=True)
    
    # 2. Emulate CLI but with wrong schema version
    new_views = []
    for idx, (img, view) in enumerate(zip(mv_result.images, mv_result.views)):
        filename = f"view_{idx}.png"
        img.save(out_dir / filename)
        new_views.append({
            "azimuth": view.azimuth_deg,
            "elevation": view.elevation_deg,
            "filename": filename
        })
    
    result_dict = mv_result.to_dict()
    result_dict["views"] = new_views
    
    manifest = {
        "manifest_schema_version": "0.2", # Forward-incompatible schema
        "result": result_dict
    }
    manifest_path = out_dir / "manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f)
        
    forge_provider = forge_ensemble.MockProvider()
    
    with pytest.raises(IncompatibleManifestError, match="Unsupported manifest_schema_version: 0.2"):
        forge_provider.reconstruct(manifest_path, forge_ensemble.ForgeConfig())
