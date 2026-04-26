"""
Phase 3 visual metric tests.
"""
import warnings
from pathlib import Path
import numpy as np
import pytest
import trimesh

from fidelity_gate.metrics_visual import (
    make_camera_rig,
    render_views,
    ssim_score,
    lpips_score,
    dists_score
)

REF = Path('tests/fixtures/sphere_reference.glb')
REF_OBJ = Path('tests/fixtures/sphere_reference.obj')
DEFORMED = Path('tests/fixtures/sphere_deformed.glb')

@pytest.fixture
def ref_mesh():
    return trimesh.load(str(REF), force='mesh')

def test_make_camera_rig_count(ref_mesh):
    rig = make_camera_rig(ref_mesh)
    assert len(rig) == 8, f"Expected 8 cameras, got {len(rig)}"

def test_make_camera_rig_positions(ref_mesh):
    rig = make_camera_rig(ref_mesh)
    # Just sample a couple. The gate command verified this exactly.
    assert np.allclose(rig[0].position, [2.0, 0.0, 0.0])
    assert np.allclose(rig[1].position, [-2.0, 0.0, 0.0])
    assert np.allclose(rig[6].position, [1.15470054, 1.15470054, 1.15470054])

def test_make_camera_rig_lookat(ref_mesh):
    rig = make_camera_rig(ref_mesh)
    centroid = ref_mesh.bounding_box.centroid
    for cam in rig:
        assert np.allclose(cam.look_at, centroid), "Cameras must look at AABB centroid"

def test_render_views_shape(ref_mesh):
    rig = make_camera_rig(ref_mesh)
    v = render_views(ref_mesh, rig)
    assert v.shape == (8, 256, 256, 3)
    assert v.dtype == np.float32

def test_render_views_range(ref_mesh):
    rig = make_camera_rig(ref_mesh)
    v = render_views(ref_mesh, rig)
    assert v.min() >= 0.0
    assert v.max() <= 1.0

def test_render_views_determinism(ref_mesh):
    rig = make_camera_rig(ref_mesh)
    v1 = render_views(ref_mesh, rig)
    v2 = render_views(ref_mesh, rig)
    np.testing.assert_array_equal(v1, v2)

def test_ssim_identical():
    assert ssim_score(REF, REF) == 1.0

def test_ssim_resaved_glb_obj():
    assert ssim_score(REF, REF_OBJ) == 1.0

def test_ssim_deformed_lt_resaved():
    s_re = ssim_score(REF, REF_OBJ)
    s_df = ssim_score(REF, DEFORMED)
    assert s_df < s_re

def test_lpips_identical():
    assert lpips_score(REF, REF) == 0.0

def test_lpips_resaved():
    assert lpips_score(REF, REF_OBJ) == 0.0

def test_lpips_deformed_gt_resaved():
    l_re = lpips_score(REF, REF_OBJ)
    l_df = lpips_score(REF, DEFORMED)
    assert l_df > l_re

def test_dists_stub_returns_unverified():
    res = dists_score(REF, REF)
    assert res[0] is None
    assert res[1] == 'UNVERIFIED'

def test_dists_warns_once():
    import fidelity_gate.metrics_visual as mv
    mv._dists_warned = False  # Reset global state for test isolation
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        dists_score(REF, REF)
        dists_score(REF, REF)
        assert len(w) == 1
        assert "piq dep not approved" in str(w[-1].message)
