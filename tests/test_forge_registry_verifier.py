import pytest
import json
import shutil
from pathlib import Path
from forge_registry import register_multiview, register_forge, verify_chain

def test_verify_empty_registry(tmp_path):
    registry = tmp_path / "registry.jsonl"
    registry.touch()
    
    result = verify_chain(registry)
    assert result.valid is True
    assert result.total_entries == 0

def test_verify_genesis_only(tmp_path):
    registry = tmp_path / "registry.jsonl"
    manifest = Path("/tmp/mv_out/manifest.json")
    
    register_multiview(manifest, registry)
    result = verify_chain(registry)
    
    assert result.valid is True
    assert result.total_entries == 1

def test_verify_three_entries_clean(tmp_path):
    registry = tmp_path / "registry.jsonl"
    mv_manifest = Path("/tmp/mv_out/manifest.json")
    forge_manifest = Path("/tmp/forge_out/cube.glb.manifest.json")
    
    register_multiview(mv_manifest, registry)
    register_forge(forge_manifest, registry)
    register_multiview(mv_manifest, registry)
    
    result = verify_chain(registry)
    
    assert result.valid is True
    assert result.total_entries == 3

def test_verify_tampered_seal(tmp_path):
    registry = tmp_path / "registry.jsonl"
    manifest = Path("/tmp/mv_out/manifest.json")
    
    register_multiview(manifest, registry)
    register_multiview(manifest, registry)
    
    # Tamper the seal of the first entry
    with open(registry, "r", encoding="utf-8") as f:
        lines = f.readlines()
        
    entry_dict = json.loads(lines[0])
    entry_dict["seal_sha256"] = "evil_seal"
    lines[0] = json.dumps(entry_dict) + "\n"
    
    with open(registry, "w", encoding="utf-8") as f:
        f.writelines(lines)
        
    result = verify_chain(registry)
    
    assert result.valid is False
    assert result.first_failed_index == 0
    assert any("tampered_seal" in e for e in result.errors)

def test_verify_broken_link(tmp_path):
    registry = tmp_path / "registry.jsonl"
    manifest = Path("/tmp/mv_out/manifest.json")
    
    register_multiview(manifest, registry)
    register_multiview(manifest, registry)
    
    # Tamper the prev link of the second entry
    with open(registry, "r", encoding="utf-8") as f:
        lines = f.readlines()
        
    entry_dict = json.loads(lines[1])
    entry_dict["chain_prev_sha256"] = "evil_link"
    lines[1] = json.dumps(entry_dict) + "\n"
    
    with open(registry, "w", encoding="utf-8") as f:
        f.writelines(lines)
        
    result = verify_chain(registry)
    
    # The second entry's seal will ALSO be tampered because we mutated its json payload!
    # Let's fix its seal so it ONLY fails on broken_link
    from forge_registry.chain import compute_seal_sha256
    entry_dict["seal_sha256"] = compute_seal_sha256(entry_dict)
    lines[1] = json.dumps(entry_dict) + "\n"
    
    with open(registry, "w", encoding="utf-8") as f:
        f.writelines(lines)
        
    result = verify_chain(registry)
    
    assert result.valid is False
    assert result.first_failed_index == 1
    assert any("broken_link" in e for e in result.errors)

def test_verify_check_artifacts_missing(tmp_path):
    registry = tmp_path / "registry.jsonl"
    manifest = Path("/tmp/mv_out/manifest.json")
    
    register_multiview(manifest, registry)
    
    # We can't delete the real fixture, so let's point the registry path to a fake manifest
    with open(registry, "r", encoding="utf-8") as f:
        lines = f.readlines()
        
    entry_dict = json.loads(lines[0])
    entry_dict["artifact_manifest_path"] = str(tmp_path / "missing.json")
    from forge_registry.chain import compute_seal_sha256
    entry_dict["seal_sha256"] = compute_seal_sha256(entry_dict)
    lines[0] = json.dumps(entry_dict) + "\n"
    
    with open(registry, "w", encoding="utf-8") as f:
        f.writelines(lines)
        
    result = verify_chain(registry, check_artifacts=True)
    
    assert result.valid is False
    assert result.first_failed_index == 0
    assert any("ArtifactMissingError" in e for e in result.errors)
