import pytest
import os
import json
import subprocess
from pathlib import Path
from forge_registry import register_multiview, register_forge
from forge_registry.chain import CHAIN_GENESIS_PREV
from forge_ensemble.manifest_loader import IncompatibleManifestError

@pytest.fixture(scope="session", autouse=True)
def setup_fixtures():
    """Ensure Module 2 and Module 3 fixtures exist."""
    mv_manifest = Path("/tmp/mv_out/manifest.json")
    if not mv_manifest.exists():
        subprocess.run(
            ["uv", "run", "python", "-m", "multiview_synth", "synth", "--provider", "mock", "--input", "tests/fixtures/synth_smoke_input.png", "--out", "/tmp/mv_out", "--seed", "42"],
            check=True
        )
        
    forge_manifest = Path("/tmp/forge_out/cube.glb.manifest.json")
    if not forge_manifest.exists():
        subprocess.run(
            ["uv", "run", "python", "-m", "forge_ensemble", "reconstruct", "--manifest", "/tmp/mv_out/manifest.json", "--provider", "mock", "--out", "/tmp/forge_out/cube.glb", "--seed", "42"],
            check=True
        )

def test_register_multiview_genesis(tmp_path):
    registry = tmp_path / "registry.jsonl"
    manifest = Path("/tmp/mv_out/manifest.json")
    
    entry = register_multiview(manifest, registry)
    
    assert entry.chain_index == 0
    assert entry.chain_prev_sha256 == CHAIN_GENESIS_PREV
    assert entry.module_source == "multiview_synth"
    
    with open(registry, "r", encoding="utf-8") as f:
        lines = f.readlines()
    assert len(lines) == 1
    data = json.loads(lines[0])
    assert data["chain_index"] == 0

def test_register_forge_after_multiview(tmp_path):
    registry = tmp_path / "registry.jsonl"
    mv_manifest = Path("/tmp/mv_out/manifest.json")
    forge_manifest = Path("/tmp/forge_out/cube.glb.manifest.json")
    
    entry1 = register_multiview(mv_manifest, registry)
    entry2 = register_forge(forge_manifest, registry)
    
    assert entry2.chain_index == 1
    assert entry2.chain_prev_sha256 == entry1.seal_sha256
    assert entry2.module_source == "forge_ensemble"
    
    with open(registry, "r", encoding="utf-8") as f:
        lines = f.readlines()
    assert len(lines) == 2

def test_register_invalid_schema_version(tmp_path):
    registry = tmp_path / "registry.jsonl"
    manifest = tmp_path / "manifest.json"
    manifest.write_text('{"manifest_schema_version": "0.2"}', encoding="utf-8")
    
    with pytest.raises(IncompatibleManifestError):
        register_multiview(manifest, registry)

def test_register_missing_view_file(tmp_path):
    registry = tmp_path / "registry.jsonl"
    
    manifest_data = {
        "manifest_schema_version": "0.1",
        "result": {
            "views": [{} for _ in range(6)]
        }
    }
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(manifest_data), encoding="utf-8")
    
    # Missing view_0.png etc.
    with pytest.raises(FileNotFoundError):
        register_multiview(manifest, registry)

def test_register_artifact_hash_deterministic(tmp_path):
    registry = tmp_path / "registry.jsonl"
    manifest = Path("/tmp/mv_out/manifest.json")
    
    entry1 = register_multiview(manifest, registry)
    registry.unlink()
    
    entry2 = register_multiview(manifest, registry)
    
    # The artifact hash must be mathematically deterministic based on files on disk
    assert entry1.artifact_sha256 == entry2.artifact_sha256

def test_register_appends_idempotently(tmp_path):
    registry = tmp_path / "registry.jsonl"
    manifest = Path("/tmp/mv_out/manifest.json")
    
    entry1 = register_multiview(manifest, registry)
    entry2 = register_multiview(manifest, registry)
    
    assert entry1.chain_index == 0
    assert entry2.chain_index == 1
    assert entry2.chain_prev_sha256 == entry1.seal_sha256
