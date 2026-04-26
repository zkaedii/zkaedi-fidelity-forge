import pytest
from pathlib import Path
from fidelity_gate.metrics_topology import (
    quad_ratio,
    edge_flow_regularity,
    non_manifold_edge_count,
    tri_quad_mix,
)

FIXTURES_DIR = Path('tests/fixtures')
SPHERE_REF_GLB = FIXTURES_DIR / 'sphere_reference.glb'
SPHERE_REF_OBJ = FIXTURES_DIR / 'sphere_reference.obj'
SPHERE_DEF_GLB = FIXTURES_DIR / 'sphere_deformed.glb'
QUAD_MESH = FIXTURES_DIR / 'quad_mesh.obj'
TRI_MESH = FIXTURES_DIR / 'tri_mesh.glb'
NONMANIFOLD = FIXTURES_DIR / 'nonmanifold.glb'

ALL_FIXTURES = [
    SPHERE_REF_GLB, SPHERE_REF_OBJ, SPHERE_DEF_GLB,
    QUAD_MESH, TRI_MESH, NONMANIFOLD
]

# quad_ratio tests
def test_quad_ratio_pure_tri_glb():
    assert quad_ratio(SPHERE_REF_GLB) == 0.0

def test_quad_ratio_pure_tri_obj():
    assert quad_ratio(SPHERE_REF_OBJ) == 0.0

def test_quad_ratio_pure_quad():
    assert quad_ratio(QUAD_MESH) == 1.0

def test_quad_ratio_returns_zero_for_glb():
    # Any GLB returns 0.0 by definition
    assert quad_ratio(SPHERE_DEF_GLB) == 0.0
    assert quad_ratio(TRI_MESH) == 0.0
    assert quad_ratio(NONMANIFOLD) == 0.0

# edge_flow_regularity tests
def test_edge_flow_in_unit_interval():
    for f in ALL_FIXTURES:
        v = edge_flow_regularity(f)
        assert 0.0 <= v <= 1.0

def test_edge_flow_sphere_ref_seal():
    v1 = edge_flow_regularity(SPHERE_REF_GLB)
    v2 = edge_flow_regularity(SPHERE_REF_OBJ)
    assert v1 == pytest.approx(0.934998, abs=1e-6)
    assert v2 == pytest.approx(0.934998, abs=1e-6)

def test_edge_flow_deformed_lt_reference():
    ref = edge_flow_regularity(SPHERE_REF_GLB)
    def_ = edge_flow_regularity(SPHERE_DEF_GLB)
    assert def_ < ref

# non_manifold_edge_count tests
def test_nm_count_sphere_zero():
    assert non_manifold_edge_count(SPHERE_REF_GLB) == 0

def test_nm_count_nonmanifold_pos():
    assert non_manifold_edge_count(NONMANIFOLD) > 0

def test_nm_count_quad_mesh_boundaries():
    # Expected 8 due to boundaries on flat grid
    assert non_manifold_edge_count(QUAD_MESH) == 8

# tri_quad_mix tests
def test_tri_quad_sums_to_one():
    for f in ALL_FIXTURES:
        t, q = tri_quad_mix(f)
        assert t + q == pytest.approx(1.0, abs=1e-9)

def test_tri_quad_pure_tri():
    assert tri_quad_mix(SPHERE_REF_GLB) == (1.0, 0.0)

def test_tri_quad_pure_quad():
    assert tri_quad_mix(QUAD_MESH) == (0.0, 1.0)

# orthogonal property test
def test_nonmanifold_high_edge_flow():
    # Documents that edge_flow and nm_count measure orthogonal properties
    flow = edge_flow_regularity(NONMANIFOLD)
    nm = non_manifold_edge_count(NONMANIFOLD)
    assert flow > 0.9
    assert nm > 0

# determinism test
def test_topology_metrics_deterministic():
    for f in ALL_FIXTURES:
        q1 = quad_ratio(f)
        q2 = quad_ratio(f)
        assert q1 == q2

        e1 = edge_flow_regularity(f)
        e2 = edge_flow_regularity(f)
        assert e1 == e2

        n1 = non_manifold_edge_count(f)
        n2 = non_manifold_edge_count(f)
        assert n1 == n2

        t1 = tri_quad_mix(f)
        t2 = tri_quad_mix(f)
        assert t1 == t2
