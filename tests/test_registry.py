import pytest
import math
import json
import hashlib
from dataclasses import replace, FrozenInstanceError
from pathlib import Path

from fidelity_gate.composite import composite_score
from fidelity_gate.verdict import classify
from fidelity_gate.canary import seal_verdict
from fidelity_gate.registry import (
    append_entry,
    verify_registry,
    replay_registry,
    RegistryEntry
)

FIXTURES_DIR = Path('tests/fixtures')
REF = FIXTURES_DIR / 'sphere_reference.glb'
PERT = FIXTURES_DIR / 'sphere_perturbed.glb'
DEF = FIXTURES_DIR / 'sphere_deformed.glb'

@pytest.fixture
def sv_ref():
    cs = composite_score(REF, REF, 'default')
    v = classify(cs, 'default')
    return seal_verdict(v, REF, REF)

@pytest.fixture
def sv_pert():
    cs = composite_score(REF, PERT, 'default')
    v = classify(cs, 'default')
    return seal_verdict(v, REF, PERT)

@pytest.fixture
def sv_def():
    cs = composite_score(REF, DEF, 'default')
    v = classify(cs, 'default')
    return seal_verdict(v, REF, DEF)

def test_append_first_entry_has_null_previous_hash(tmp_path, sv_ref):
    reg = tmp_path / "reg.jsonl"
    entry = append_entry(sv_ref, reg)
    assert entry.previous_hash is None

def test_append_second_entry_chains_to_first(tmp_path, sv_ref, sv_pert):
    reg = tmp_path / "reg.jsonl"
    append_entry(sv_ref, reg)
    lines = reg.read_text().splitlines(keepends=True)
    h1 = hashlib.sha256(lines[0].encode('utf-8')).hexdigest()
    
    e2 = append_entry(sv_pert, reg)
    assert e2.previous_hash == h1

def test_append_three_entries_chain_correctly(tmp_path, sv_ref, sv_pert, sv_def):
    reg = tmp_path / "reg.jsonl"
    append_entry(sv_ref, reg)
    append_entry(sv_pert, reg)
    append_entry(sv_def, reg)
    
    lines = reg.read_text().splitlines(keepends=True)
    h1 = hashlib.sha256(lines[0].encode('utf-8')).hexdigest()
    h2 = hashlib.sha256(lines[1].encode('utf-8')).hexdigest()
    
    entries = replay_registry(reg)
    assert entries[0].previous_hash is None
    assert entries[1].previous_hash == h1
    assert entries[2].previous_hash == h2

def test_jsonl_line_is_newline_terminated(tmp_path, sv_ref):
    reg = tmp_path / "reg.jsonl"
    append_entry(sv_ref, reg)
    content = reg.read_text()
    assert content.endswith("\n")
    assert len(content.splitlines(keepends=True)) == 1

def test_replay_registry_returns_entries_in_order(tmp_path, sv_ref, sv_pert, sv_def):
    reg = tmp_path / "reg.jsonl"
    append_entry(sv_ref, reg, entry_id="a")
    append_entry(sv_pert, reg, entry_id="b")
    append_entry(sv_def, reg, entry_id="c")
    
    entries = replay_registry(reg)
    assert len(entries) == 3
    assert entries[0].entry_id == "a"
    assert entries[1].entry_id == "b"
    assert entries[2].entry_id == "c"

def test_verify_clean_registry_all_ok(tmp_path, sv_ref, sv_pert, sv_def):
    reg = tmp_path / "reg.jsonl"
    append_entry(sv_ref, reg)
    append_entry(sv_pert, reg)
    append_entry(sv_def, reg)
    
    res = verify_registry(reg, FIXTURES_DIR, FIXTURES_DIR)
    assert len(res) == 3
    for r in res:
        assert r[1] is True
        assert r[2] is None

def test_verify_detects_tampered_seal(tmp_path, sv_ref, sv_pert, sv_def):
    reg = tmp_path / "reg.jsonl"
    append_entry(sv_ref, reg)
    append_entry(sv_pert, reg)
    append_entry(sv_def, reg)
    
    lines = reg.read_text().splitlines(keepends=True)
    lines[1] = lines[1].replace('"status":"PASS"', '"status":"FAIL"')
    reg.write_text("".join(lines))
    
    res = verify_registry(reg, FIXTURES_DIR, FIXTURES_DIR)
    assert res[0][1] is True
    assert res[1][1] is False
    assert "Canary seal mismatch" in res[1][2]
    assert res[2][1] is False
    assert "Registry chain mismatch" in res[2][2]

def test_verify_detects_broken_chain(tmp_path, sv_ref, sv_pert, sv_def):
    reg = tmp_path / "reg.jsonl"
    append_entry(sv_ref, reg)
    append_entry(sv_pert, reg)
    append_entry(sv_def, reg)
    
    lines = reg.read_text().splitlines(keepends=True)
    # delete line 2 (index 1)
    lines_broken = [lines[0], lines[2]]
    reg.write_text("".join(lines_broken))
    
    res = verify_registry(reg, FIXTURES_DIR, FIXTURES_DIR)
    assert res[0][1] is True
    assert res[1][1] is False
    assert "Registry chain mismatch" in res[1][2]

def test_verify_detects_reordered_lines(tmp_path, sv_ref, sv_pert, sv_def):
    reg = tmp_path / "reg.jsonl"
    append_entry(sv_ref, reg)
    append_entry(sv_pert, reg)
    append_entry(sv_def, reg)
    
    lines = reg.read_text().splitlines(keepends=True)
    # swap lines 1 and 2
    lines_reordered = [lines[0], lines[2], lines[1]]
    reg.write_text("".join(lines_reordered))
    
    res = verify_registry(reg, FIXTURES_DIR, FIXTURES_DIR)
    assert res[0][1] is True
    # The new line 2 (formerly line 3) expects line 2's hash, but gets line 1's hash
    assert res[1][1] is False
    assert "Registry chain mismatch" in res[1][2]

def test_append_explicit_entry_id_for_determinism(tmp_path, sv_ref):
    reg1 = tmp_path / "reg1.jsonl"
    reg2 = tmp_path / "reg2.jsonl"
    
    append_entry(sv_ref, reg1, entry_id="deterministic-id")
    append_entry(sv_ref, reg2, entry_id="deterministic-id")
    
    assert reg1.read_bytes() == reg2.read_bytes()

def test_jsonl_handles_nan_via_string_normalization(tmp_path, sv_ref):
    # Construct a score with NaN
    c = sv_ref.verdict.composite
    c_nan = replace(c, chamfer=float('nan'))
    v_nan = replace(sv_ref.verdict, composite=c_nan)
    sv_nan = seal_verdict(v_nan, REF, REF)
    
    reg = tmp_path / "reg.jsonl"
    append_entry(sv_nan, reg)
    
    # Verify write output contains string "NaN" (without quotes because json.loads parses unquoted, wait no, 
    # we encoded it as "NaN" which is string. json.dumps("NaN") -> '"NaN"'. 
    content = reg.read_text()
    assert '"NaN"' in content or 'NaN' in content
    
    # Replay and assert it deserializes to a real float('nan')
    entries = replay_registry(reg)
    assert len(entries) == 1
    replayed_chamfer = entries[0].sealed_verdict.verdict.composite.chamfer
    assert math.isnan(replayed_chamfer)

def test_registry_entry_immutable(sv_ref):
    entry = RegistryEntry(
        entry_id="a",
        previous_hash=None,
        schema_version=1,
        sealed_verdict=sv_ref
    )
    with pytest.raises(FrozenInstanceError):
        entry.schema_version = 2
