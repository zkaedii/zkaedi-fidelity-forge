"""
tests/conftest.py — Shared fixtures for fidelity_gate test suite.

All synthetic mesh fixtures are generated programmatically on first run
and cached in tests/fixtures/. Idempotent — safe to run multiple times.

Fixtures generated:
    sphere_reference_path       — icosphere (subdivisions=4), GLB
    sphere_reference_obj_path   — same icosphere re-exported as OBJ
                                  (different file bytes, same geometry;
                                  does NOT trigger content-hash short-circuit)
    sphere_deformed_path        — reference + 0.05 displacement (seed=42), GLB
    tri_mesh_path               — icosphere (tri-only), GLB
    quad_mesh_path              — 2×2 quad grid, OBJ (quads preserved pre-triangulation)
    nonmanifold_mesh_path       — two tetrahedra sharing one edge (non-manifold), GLB

All meshes are in unit-scale coordinates (bounding box ≈ [-1, 1]³).
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest
import trimesh

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _ensure_fixtures_dir() -> None:
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)


# ── Sphere reference ────────────────────────────────────────────────────────

def _make_sphere_reference() -> Path:
    out = FIXTURES_DIR / "sphere_reference.glb"
    if out.exists():
        return out
    mesh = trimesh.creation.icosphere(subdivisions=4)
    mesh.export(str(out))
    return out


# ── Sphere reference re-exported as OBJ ─────────────────────────────────────
# Same geometry as sphere_reference.glb; different file format → different
# bytes → content-hash short-circuit does NOT fire. Used to validate that
# independent-sampling Chamfer / F-score stays below the noise floor
# (< 1e-3 at N=10k) for geometrically identical but byte-distinct files.

def _make_sphere_reference_obj() -> Path:
    out = FIXTURES_DIR / "sphere_reference.obj"
    if out.exists():
        return out
    mesh = trimesh.creation.icosphere(subdivisions=4)
    mesh.export(str(out))
    return out



# ── Sphere deformed ─────────────────────────────────────────────────────────

def _make_sphere_deformed() -> Path:
    out = FIXTURES_DIR / "sphere_deformed.glb"
    if out.exists():
        return out
    rng = np.random.default_rng(42)
    mesh = trimesh.creation.icosphere(subdivisions=4)
    displacement = rng.uniform(-0.05, 0.05, size=mesh.vertices.shape)
    mesh.vertices = mesh.vertices + displacement
    mesh.export(str(out))
    return out


# ── Tri-only mesh (icosphere = always triangulated) ─────────────────────────

def _make_tri_mesh() -> Path:
    out = FIXTURES_DIR / "tri_mesh.glb"
    if out.exists():
        return out
    mesh = trimesh.creation.icosphere(subdivisions=2)
    mesh.export(str(out))
    return out


# ── Quad mesh (OBJ, pre-triangulation quads preserved) ──────────────────────

def _make_quad_mesh() -> Path:
    """2×2 grid of quads exported as OBJ. Trimesh loads quads from OBJ."""
    out = FIXTURES_DIR / "quad_mesh.obj"
    if out.exists():
        return out
    # 3×3 grid of vertices → 2×2 = 4 quads
    verts = []
    for i in range(3):
        for j in range(3):
            verts.append([float(i), float(j), 0.0])
    quads = [
        [0, 1, 4, 3],
        [1, 2, 5, 4],
        [3, 4, 7, 6],
        [4, 5, 8, 7],
    ]
    lines = ["# quad_mesh.obj — 2×2 quad grid for topology tests\n"]
    for v in verts:
        lines.append(f"v {v[0]} {v[1]} {v[2]}\n")
    for q in quads:
        # OBJ is 1-indexed
        lines.append(f"f {q[0]+1} {q[1]+1} {q[2]+1} {q[3]+1}\n")
    out.write_text("".join(lines))
    return out


# ── Non-manifold mesh ────────────────────────────────────────────────────────

def _make_nonmanifold_mesh() -> Path:
    """Two tetrahedra sharing a single edge — classic non-manifold geometry."""
    out = FIXTURES_DIR / "nonmanifold.glb"
    if out.exists():
        return out
    # Tet 1: vertices 0,1,2,3  — shared edge: 0-1
    # Tet 2: vertices 0,1,4,5  — shares edge 0-1 with tet 1
    vertices = np.array([
        [0.0, 0.0, 0.0],  # 0  shared
        [1.0, 0.0, 0.0],  # 1  shared
        [0.5, 1.0, 0.0],  # 2
        [0.5, 0.5, 1.0],  # 3
        [0.5,-1.0, 0.0],  # 4
        [0.5,-0.5, 1.0],  # 5
    ], dtype=np.float64)
    faces = np.array([
        # Tet 1
        [0, 1, 2], [0, 2, 3], [0, 3, 1], [1, 3, 2],
        # Tet 2
        [0, 4, 1], [0, 5, 4], [0, 1, 5], [1, 4, 5],
    ], dtype=np.int64)
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    mesh.export(str(out))
    return out


# ── Pytest fixtures ──────────────────────────────────────────────────────────

@pytest.fixture(scope="session", autouse=True)
def ensure_fixtures() -> None:
    """Generate all fixture files once per test session."""
    _ensure_fixtures_dir()
    _make_sphere_reference()
    _make_sphere_reference_obj()
    _make_sphere_deformed()
    _make_tri_mesh()
    _make_quad_mesh()
    _make_nonmanifold_mesh()


@pytest.fixture(scope="session")
def sphere_reference_path(ensure_fixtures) -> Path:
    return FIXTURES_DIR / "sphere_reference.glb"


@pytest.fixture(scope="session")
def sphere_reference_obj_path(ensure_fixtures) -> Path:
    """Same icosphere as sphere_reference_path, re-exported as OBJ.

    File bytes differ from the GLB → SHA-256 mismatch → content-hash
    short-circuit does NOT fire. Exercises independent-sampling code path.
    """
    return FIXTURES_DIR / "sphere_reference.obj"


@pytest.fixture(scope="session")
def sphere_deformed_path(ensure_fixtures) -> Path:
    return FIXTURES_DIR / "sphere_deformed.glb"


@pytest.fixture(scope="session")
def tri_mesh_path(ensure_fixtures) -> Path:
    return FIXTURES_DIR / "tri_mesh.glb"


@pytest.fixture(scope="session")
def quad_mesh_path(ensure_fixtures) -> Path:
    return FIXTURES_DIR / "quad_mesh.obj"


@pytest.fixture(scope="session")
def nonmanifold_mesh_path(ensure_fixtures) -> Path:
    return FIXTURES_DIR / "nonmanifold.glb"
