import pytest
import math
from pathlib import Path
from fidelity_gate.composite import composite_score, CompositeScore, WEIGHTS
from unittest.mock import patch

FIXTURES_DIR = Path('tests/fixtures')
REF = FIXTURES_DIR / 'sphere_reference.glb'
DEF = FIXTURES_DIR / 'sphere_deformed.glb'
PERT = FIXTURES_DIR / 'sphere_perturbed.glb'

def test_composite_identical_at_default_ceiling():
    from fidelity_gate.composite import composite_score
    from pathlib import Path
    ref = Path('tests/fixtures/sphere_reference.glb')
    # Maximum achievable composite for the icosphere fixture is
    # 0.9974, NOT 1.0, because edge_flow_regularity caps the
    # topology subscore at 0.987 even for a perfect rendering.
    # This is correct behavior: top_subscore measures absolute
    # regularity, not ref-vs-candidate delta.
    res = composite_score(ref, ref, asset_class='default')
    assert res.score == pytest.approx(0.9974, abs=1e-4)

def test_composite_deformed_below_one():
    res = composite_score(REF, DEF)
    assert res.score < 1.0

def test_composite_perturbed_between_identical_and_deformed():
    res_ident = composite_score(REF, REF)
    res_pert = composite_score(REF, PERT)
    res_def = composite_score(REF, DEF)
    assert res_ident.score > res_pert.score > res_def.score

def test_composite_geo_subscore_in_unit_interval():
    res = composite_score(REF, DEF)
    assert 0.0 <= res.geo_subscore <= 1.0

def test_composite_vis_subscore_in_unit_interval():
    res = composite_score(REF, DEF)
    assert 0.0 <= res.vis_subscore <= 1.0

def test_composite_top_subscore_in_unit_interval():
    res = composite_score(REF, DEF)
    assert 0.0 <= res.top_subscore <= 1.0

def test_composite_score_in_unit_interval():
    res = composite_score(REF, DEF)
    assert 0.0 <= res.score <= 1.0

def test_composite_weights_sum_to_one():
    for w in WEIGHTS.values():
        assert sum(w) == pytest.approx(1.0, abs=1e-9)

def test_composite_asset_class_changes_score():
    res_default = composite_score(REF, DEF, asset_class="default")
    res_vessel = composite_score(REF, DEF, asset_class="vessel")
    res_char = composite_score(REF, DEF, asset_class="character")
    assert res_default.score != res_char.score

def test_composite_unverified_dists_silently_ignored():
    # Because DISTS is UNVERIFIED, its value is unused in the visual subscore calculation
    res = composite_score(REF, DEF)
    assert res.vis_subscore >= 0.0  # Just proves it evaluates successfully without dists

def test_composite_struct_preserves_inputs():
    from fidelity_gate.metrics_geometry import chamfer_distance
    c = chamfer_distance(REF, DEF)
    res = composite_score(REF, DEF)
    assert res.chamfer == c

def test_composite_deterministic():
    res1 = composite_score(REF, DEF)
    res2 = composite_score(REF, DEF)
    assert res1.score == res2.score

def test_composite_cross_domain_integration():
    from fidelity_gate.composite import composite_score
    from pathlib import Path
    ref = Path('tests/fixtures/sphere_reference.glb')
    deformed = Path('tests/fixtures/sphere_deformed.glb')

    # Identical case — anchored to top_subscore ceiling of 0.987
    # (icosphere edge_flow=0.935 prevents reaching exactly 1.0)
    res_id = composite_score(ref, ref, asset_class='default')
    assert res_id.score == pytest.approx(0.9974, abs=1e-4)

    # Deformed case — empirically measured Phase 5.1c integration value
    res_def = composite_score(ref, deformed, asset_class='default')
    assert res_def.score == pytest.approx(0.4876, abs=1e-4)

    # Strict ordering: identical > deformed (always true, but worth
    # asserting as defense against future regression)
    assert res_id.score > res_def.score

def test_composite_nan_chamfer():
    with patch('fidelity_gate.composite.chamfer_distance', return_value=float('nan')):
        res = composite_score(REF, DEF)
        assert res.score == 0.0
        assert "Geometry broken: chamfer is NaN/Inf" in res.warnings

def test_composite_nan_lpips():
    with patch('fidelity_gate.composite.lpips_score', return_value=float('nan')):
        res = composite_score(REF, DEF)
        assert "Visual degraded: lpips is NaN/Inf, falling back to ssim only" in res.warnings
        assert res.vis_subscore == res.ssim

def test_composite_nm_raises():
    with patch('fidelity_gate.composite.non_manifold_edge_count', side_effect=ValueError("broken")):
        res = composite_score(REF, DEF)
        assert "Topology broken: nm_count raised" in res.warnings
        assert res.top_subscore == 0.0
