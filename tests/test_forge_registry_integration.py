import pytest
import os
import json
import time
import subprocess
from pathlib import Path
from forge_registry import register_multiview, register_forge, verify_chain
from forge_registry.chain import CHAIN_GENESIS_PREV

def _run_clis(tmp_path):
    """
    Helper to run Module 2 and Module 3 CLIs via subprocess.
    Justification: We invoke CLIs as subprocesses instead of importing public APIs
    because this is a true end-to-end integration test. We want to test the exact
    side-effects (manifest generation, disk writes, paths) produced by a real user
    running the pipeline from a shell, mimicking the exact inputs to forge_registry.
    """
    mv_out = tmp_path / "mv_out"
    mv_out.mkdir()
    
    # Needs a real input png, we use the smoke input from fixtures
    input_png = Path("tests/fixtures/synth_smoke_input.png")
    
    subprocess.run([
        "uv", "run", "python", "-m", "multiview_synth", "synth",
        "--provider", "mock",
        "--input", str(input_png),
        "--out", str(mv_out),
        "--seed", "42"
    ], check=True)
    
    forge_out = tmp_path / "forge_out"
    forge_out.mkdir()
    mv_manifest = mv_out / "manifest.json"
    forge_glb = forge_out / "cube.glb"
    
    subprocess.run([
        "uv", "run", "python", "-m", "forge_ensemble", "reconstruct",
        "--manifest", str(mv_manifest),
        "--provider", "mock",
        "--out", str(forge_glb),
        "--seed", "42"
    ], check=True)
    
    return mv_manifest, forge_out / "cube.glb.manifest.json"

def test_end_to_end_chain_clean(tmp_path):
    mv_manifest, forge_manifest = _run_clis(tmp_path)
    registry_path = tmp_path / "forge_registry.jsonl"
    
    entry1 = register_multiview(mv_manifest, registry_path)
    assert entry1.chain_index == 0
    assert entry1.chain_prev_sha256 == CHAIN_GENESIS_PREV
    
    entry2 = register_forge(forge_manifest, registry_path)
    assert entry2.chain_index == 1
    assert entry2.chain_prev_sha256 == entry1.seal_sha256
    
    # Benchmark without artifacts
    t0 = time.time()
    res1 = verify_chain(registry_path, check_artifacts=False)
    t1 = time.time()
    assert res1.valid is True
    assert res1.total_entries == 2
    assert res1.errors == []
    print(f"\nVerify without artifacts took: {(t1-t0)*1000:.3f} ms")
    
    # Benchmark with artifacts
    t2 = time.time()
    res2 = verify_chain(registry_path, check_artifacts=True)
    t3 = time.time()
    assert res2.valid is True
    print(f"Verify with artifacts took: {(t3-t2)*1000:.3f} ms")

def test_tamper_detection_breaks_chain(tmp_path):
    mv_manifest, forge_manifest = _run_clis(tmp_path)
    registry_path = tmp_path / "forge_registry.jsonl"
    
    register_multiview(mv_manifest, registry_path)
    register_forge(forge_manifest, registry_path)
    
    # Tamper entry 0's prev hash
    with open(registry_path, "r", encoding="utf-8") as f:
        lines = f.readlines()
        
    entry0 = json.loads(lines[0])
    original_prev = entry0["chain_prev_sha256"]
    entry0["chain_prev_sha256"] = "a" * 64
    
    # Need to recompute the seal to isolate the test to ONLY the broken link
    from forge_registry.chain import compute_seal_sha256
    entry0["seal_sha256"] = compute_seal_sha256(entry0)
    lines[0] = json.dumps(entry0) + "\n"
    
    with open(registry_path, "w", encoding="utf-8") as f:
        f.writelines(lines)
        
    res = verify_chain(registry_path)
    print("res.errors:", res.errors)
    assert res.valid is False
    assert res.first_failed_index == 0
    assert any("broken_link" in e for e in res.errors)
    
    # Restore entry 0
    entry0["chain_prev_sha256"] = original_prev
    entry0["seal_sha256"] = compute_seal_sha256(entry0)
    lines[0] = json.dumps(entry0) + "\n"
    
    # Tamper entry 1's seal
    entry1 = json.loads(lines[1])
    entry1["seal_sha256"] = "b" * 64
    lines[1] = json.dumps(entry1) + "\n"
    
    with open(registry_path, "w", encoding="utf-8") as f:
        f.writelines(lines)
        
    res2 = verify_chain(registry_path)
    assert res2.valid is False
    assert res2.first_failed_index == 1
    assert any("tampered_seal" in e for e in res2.errors)

def test_artifact_modification_detected(tmp_path):
    mv_manifest, forge_manifest = _run_clis(tmp_path)
    registry_path = tmp_path / "forge_registry.jsonl"
    
    register_multiview(mv_manifest, registry_path)
    register_forge(forge_manifest, registry_path)
    
    # Mutate the actual .glb file
    glb_path = forge_manifest.parent / "cube.glb"
    with open(glb_path, "ab") as f:
        f.write(b"\\x00")
        
    res_checked = verify_chain(registry_path, check_artifacts=True)
    assert res_checked.valid is False
    assert any("artifact_modified" in e for e in res_checked.errors)
    print(f"\nTampered Verification Output: {res_checked!r}")
    
    res_unchecked = verify_chain(registry_path, check_artifacts=False)
    assert res_unchecked.valid is True
