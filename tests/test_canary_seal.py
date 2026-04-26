import pytest
from dataclasses import replace, FrozenInstanceError
from pathlib import Path
from fidelity_gate.composite import composite_score
from fidelity_gate.verdict import classify, VerdictStatus
from fidelity_gate.canary import seal_verdict, verify_seal

FIXTURES_DIR = Path('tests/fixtures')
REF = FIXTURES_DIR / 'sphere_reference.glb'
PERT = FIXTURES_DIR / 'sphere_perturbed.glb'
DEF = FIXTURES_DIR / 'sphere_deformed.glb'

def test_seal_is_deterministic():
    cs = composite_score(REF, PERT, 'default')
    v = classify(cs, 'default')
    sv1 = seal_verdict(v, REF, PERT)
    sv2 = seal_verdict(v, REF, PERT)
    assert sv1.seal == sv2.seal

def test_seal_is_content_coupled():
    v1 = classify(composite_score(REF, PERT, 'default'), 'default')
    v2 = classify(composite_score(REF, DEF, 'default'), 'default')
    sv1 = seal_verdict(v1, REF, PERT)
    sv2 = seal_verdict(v2, REF, DEF)
    assert sv1.seal != sv2.seal

def test_seal_changes_on_score_mutation():
    cs = composite_score(REF, PERT, 'default')
    v = classify(cs, 'default')
    sv_clean = seal_verdict(v, REF, PERT)
    
    mutated_cs = replace(cs, score=cs.score + 0.001)
    mutated_v = replace(v, composite=mutated_cs)
    sv_mutated = seal_verdict(mutated_v, REF, PERT)
    
    assert sv_clean.seal != sv_mutated.seal

def test_seal_changes_on_threshold_mutation():
    v = classify(composite_score(REF, PERT, 'default'), 'default')
    sv_clean = seal_verdict(v, REF, PERT)
    
    mutated_v = replace(v, pass_threshold=v.pass_threshold + 0.01)
    sv_mutated = seal_verdict(mutated_v, REF, PERT)
    
    assert sv_clean.seal != sv_mutated.seal

def test_seal_changes_on_status_mutation():
    v = classify(composite_score(REF, PERT, 'default'), 'default')
    sv_clean = seal_verdict(v, REF, PERT)
    
    mutated_v = replace(v, status=VerdictStatus.FAIL)
    sv_mutated = seal_verdict(mutated_v, REF, PERT)
    
    assert sv_clean.seal != sv_mutated.seal

def test_seal_changes_on_asset_class_mutation():
    v = classify(composite_score(REF, PERT, 'default'), 'default')
    sv_clean = seal_verdict(v, REF, PERT)
    
    mutated_v = replace(v, asset_class="character")
    sv_mutated = seal_verdict(mutated_v, REF, PERT)
    
    assert sv_clean.seal != sv_mutated.seal

def test_verify_seal_clean_returns_true():
    v = classify(composite_score(REF, PERT, 'default'), 'default')
    sv = seal_verdict(v, REF, PERT)
    ok, reason = verify_seal(sv, REF, PERT)
    assert ok is True
    assert reason is None

def test_verify_seal_detects_mutation():
    v = classify(composite_score(REF, PERT, 'default'), 'default')
    sv = seal_verdict(v, REF, PERT)
    
    mutated_v = replace(v, pass_threshold=v.pass_threshold + 0.001)
    mutated_sv = replace(sv, verdict=mutated_v)
    
    ok, reason = verify_seal(mutated_sv, REF, PERT)
    assert ok is False
    assert reason is not None
    assert reason.startswith("Canary seal mismatch")

def test_verify_seal_detects_schema_drift():
    v = classify(composite_score(REF, PERT, 'default'), 'default')
    sv = seal_verdict(v, REF, PERT)
    
    bad_sv = replace(sv, seal_schema_version=999)
    ok, reason = verify_seal(bad_sv, REF, PERT)
    
    assert ok is False
    assert reason is not None
    assert reason.startswith("Canary seal mismatch: schema_version")

def test_verify_seal_file_not_found_raises():
    v = classify(composite_score(REF, PERT, 'default'), 'default')
    sv = seal_verdict(v, REF, PERT)
    
    with pytest.raises(FileNotFoundError):
        verify_seal(sv, Path('non_existent.glb'), PERT)

def test_seal_function_pure():
    cs = composite_score(REF, PERT, 'default')
    v = classify(cs, 'default')
    v_copy = replace(v)
    
    _ = seal_verdict(v, REF, PERT)
    assert v == v_copy

def test_sealed_verdict_immutable():
    v = classify(composite_score(REF, PERT, 'default'), 'default')
    sv = seal_verdict(v, REF, PERT)
    
    with pytest.raises(FrozenInstanceError):
        sv.seal_schema_version = 2

def test_verify_seal_detects_file_swap():
    '''Seal against fixture A, verify against fixture B — the
    candidate file at the sealed candidate_hash no longer matches
    what's now at candidate_path. Tests Failure Mode A (file hash
    drift) which 5.3b's mutation tests did not cover.
    '''
    cs = composite_score(REF, PERT, 'default')
    v = classify(cs, 'default')
    sv = seal_verdict(v, REF, PERT)

    # Verify against a DIFFERENT file at the candidate position
    ok, reason = verify_seal(sv, REF, DEF)
    assert ok is False
    assert reason is not None
    assert reason.startswith('Canary seal mismatch')
    # Should specifically mention the file hash drift
    assert 'candidate' in reason.lower() or 'drift' in reason.lower()

def test_seal_hashes_match_phase_53a_baseline():
    '''Seal hashes for the canonical sphere fixtures at default
    asset class. If any of these change, something in the seal
    pipeline drifted and the audit chain is broken.
    '''
    for cand_path, expected_prefix in [
        (REF,  '93266983dd7ec1fe'),
        (PERT, 'eee41889699f38c5'),
        (DEF,  'b474197a921dd495'),
    ]:
        cs = composite_score(REF, cand_path, 'default')
        v = classify(cs, 'default')
        sv = seal_verdict(v, REF, cand_path)
        assert sv.seal.startswith(expected_prefix), \
            f'Seal drift: {cand_path.name}: {sv.seal[:16]} != {expected_prefix}'
