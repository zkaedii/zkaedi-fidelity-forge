import pytest
from pathlib import Path
import dataclasses
from fidelity_gate.composite import composite_score, CompositeScore
from fidelity_gate.verdict import (
    classify,
    VerdictStatus,
    SealedRecordError,
    PASS_THRESHOLDS,
    FAIL_THRESHOLDS,
)

FIXTURES_DIR = Path('tests/fixtures')
REF = FIXTURES_DIR / 'sphere_reference.glb'
DEF = FIXTURES_DIR / 'sphere_deformed.glb'
PERT = FIXTURES_DIR / 'sphere_perturbed.glb'

CLASSES = ["default", "vessel", "character", "artifact", "environment", "creature"]

def test_classify_reference_passes():
    for ac in CLASSES:
        cs = composite_score(REF, REF, ac)
        v = classify(cs, ac)
        assert v.status == VerdictStatus.PASS

def test_classify_perturbed_passes():
    for ac in CLASSES:
        cs = composite_score(REF, PERT, ac)
        v = classify(cs, ac)
        assert v.status == VerdictStatus.PASS

def test_classify_deformed_fails():
    for ac in CLASSES:
        cs = composite_score(REF, DEF, ac)
        v = classify(cs, ac)
        assert v.status == VerdictStatus.FAIL

def test_classify_with_warnings_returns_unverified():
    base = composite_score(REF, REF, "default")
    synthetic = dataclasses.replace(
        base,
        warnings=("LPIPS NaN, degraded to SSIM-only",)
    )
    v = classify(synthetic, "default")
    assert v.status == VerdictStatus.UNVERIFIED
    assert "warnings present" in v.reason.lower()

def test_classify_unverified_band():
    """
    Constructed (not real fixture) CompositeScore landing between
    FAIL and PASS thresholds.
    """
    base = composite_score(REF, REF, "default")
    synthetic = dataclasses.replace(
        base,
        score=0.60,        # between 0.5076 (FAIL) and 0.7044 (PASS)
        warnings=()
    )
    v = classify(synthetic, "default")
    assert v.status == VerdictStatus.UNVERIFIED
    assert "uncertain band" in v.reason.lower()

def test_classify_invalid_asset_class_raises():
    cs = composite_score(REF, REF, "default")
    with pytest.raises(SealedRecordError, match="Invalid asset class"):
        classify(cs, "fish")

def test_classify_asset_class_mismatch_raises():
    cs = composite_score(REF, REF, "vessel")
    with pytest.raises(SealedRecordError, match="Asset class mismatch"):
        classify(cs, "character")

def test_verdict_preserves_composite():
    cs = composite_score(REF, REF, "default")
    v = classify(cs, "default")
    assert v.composite is cs

def test_verdict_reason_human_readable():
    # PASS
    cs_pass = composite_score(REF, REF, "default")
    v_pass = classify(cs_pass, "default")
    assert "score" in v_pass.reason and "PASS_THRESHOLD" in v_pass.reason
    
    # FAIL
    cs_fail = composite_score(REF, DEF, "default")
    v_fail = classify(cs_fail, "default")
    assert "score" in v_fail.reason and "FAIL_THRESHOLD" in v_fail.reason

    # UNVERIFIED warnings
    synthetic_warn = dataclasses.replace(cs_pass, warnings=("some warning",))
    v_warn = classify(synthetic_warn, "default")
    assert "warnings present" in v_warn.reason.lower()
    
    # UNVERIFIED band
    synthetic_band = dataclasses.replace(cs_pass, score=0.60)
    v_band = classify(synthetic_band, "default")
    assert "uncertain band" in v_band.reason.lower()

def test_classify_deterministic():
    cs1 = composite_score(REF, PERT, "character")
    v1 = classify(cs1, "character")
    cs2 = composite_score(REF, PERT, "character")
    v2 = classify(cs2, "character")
    assert v1 == v2

def test_pass_threshold_strictly_greater_than_fail_threshold():
    for ac in CLASSES:
        assert PASS_THRESHOLDS[ac] > FAIL_THRESHOLDS[ac]
